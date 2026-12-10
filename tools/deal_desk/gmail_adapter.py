"""Read-only Gmail IMAP adapter for Deal Desk.

No connection is made at import time. Tests and offline callers should inject
``conn_factory``; the default factory is a lazy adapter to the configured
Hermes email provider and is used only by an explicitly invoked collection.
"""
from __future__ import annotations

from contextlib import suppress
from datetime import datetime, timezone
from email import policy
from email.message import Message
from email.parser import BytesParser
from email.utils import getaddresses, parsedate_to_datetime
import imaplib
import os
from pathlib import Path
import re
import socket
import ssl
from time import monotonic
from typing import Any, Callable


ACCOUNT = os.environ.get("ARCHIMEDES_EMAIL_ACCOUNT", "")
IMAP_HOST = "imap.gmail.com"
MAX_BODY_BYTES = 32 * 1024
MAX_THREADS_PER_CALL = 50
MAX_SEARCH_RESULTS = 250
MAX_RAW_MESSAGE_BYTES = 256 * 1024
MAX_HEADER_BYTES = 32 * 1024
MAX_SEARCHES_PER_CALL = 100
MAX_FETCHES_PER_CALL = 500
MAX_TOTAL_SEARCH_RESULTS = 1000
MAX_TOTAL_FETCH_BYTES = 8 * 1024 * 1024
MAX_COLLECTION_SECONDS = 45
MAX_IO_SECONDS = 10
HEADER_FIELDS = (
    "FROM TO CC SUBJECT MESSAGE-ID IN-REPLY-TO REFERENCES DATE "
    "AUTHENTICATION-RESULTS ORIGINAL-MESSAGE-ID X-ORIGINAL-MESSAGE-ID "
    "AUTO-SUBMITTED CONTENT-TYPE"
)
# Deliberately accept the non-obsolete dot-atom subset only. Quoted local
# parts/domain literals and malformed values fail closed, never get repaired.
_ATOM = r"[A-Za-z0-9!#$%&'*+\-/=?^_`{|}~]+"
_DOT_ATOM = rf"{_ATOM}(?:\.{_ATOM})*"
_MESSAGE_ID = re.compile(rf"(?<!\S)<{_DOT_ATOM}@{_DOT_ATOM}>(?!\S)")
_ADDRESS = re.compile(rf"{_DOT_ATOM}@[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*")
_FETCH_UID = re.compile(rb"\bUID\s+(\d+)\b", re.I)
_FETCH_FLAGS = re.compile(rb"\bFLAGS\s*\(([^)]*)\)", re.I)
_FETCH_SIZE = re.compile(rb"\bRFC822\.SIZE\s+(\d+)\b", re.I)
_SUPPRESSION_HEADERS = {
    'auto_submitted': 'Auto-Submitted', 'precedence': 'Precedence', 'list_id': 'List-ID',
    'list_unsubscribe': 'List-Unsubscribe', 'x_auto_response_suppress': 'X-Auto-Response-Suppress',
}


class _CollectionError(Exception):
    def __init__(self, code: str, *, source_health: dict[str, str] | None = None):
        super().__init__(code)
        self.code = code
        self.source_health = source_health


def _error_class(error: Exception) -> str:
    """Allowlisted categories only; never stringify an external exception."""
    if isinstance(error, ImportError):
        return "import_error"
    # Order matters: these network errors also inherit OSError.
    if isinstance(error, ssl.SSLCertVerificationError):
        return "tls_verification_error"
    if isinstance(error, ssl.SSLError):
        return "tls_error"
    if isinstance(error, socket.gaierror):
        return "dns_error"
    if isinstance(error, TimeoutError):
        return "timeout"
    if isinstance(error, ConnectionError):
        return "connection_error"
    if isinstance(error, PermissionError):
        return "permission_error"
    if isinstance(error, FileNotFoundError):
        return "file_not_found"
    if isinstance(error, OSError):
        return "os_error"
    if isinstance(error, imaplib.IMAP4.abort):
        return "imap_abort"
    if isinstance(error, imaplib.IMAP4.error):
        return "imap_protocol_error"
    if isinstance(error, ValueError):
        return "invalid_value"
    if isinstance(error, TypeError):
        return "invalid_type"
    return "unexpected_error"


class _Budget:
    """One aggregate budget, never reset by a new mailbox/thread/connection.

    Deadline checks surround synchronous calls; socket timeouts cap individual
    waits. They cannot preempt a blocking injected factory, DNS/config consumer,
    or a peer that trickles data forever. Use an outer process deadline for a
    hard wall-clock kill; this adapter never spawns an unowned worker thread.
    """
    def __init__(self):
        self.deadline = monotonic() + MAX_COLLECTION_SECONDS
        self.error: str | None = None
        self.usage = {"searches": 0, "fetches": 0, "search_results": 0, "fetch_bytes": 0}

    def check(self):
        if monotonic() >= self.deadline:
            self.error = "collection_time_cap_exceeded"
        if self.error:
            raise _CollectionError(self.error)

    def charge(self, name: str, amount: int, limit: int, code: str):
        self.check()
        if self.usage[name] + amount > limit:
            self.error = code
            raise _CollectionError(code)
        self.usage[name] += amount

    def timeout(self, connection: Any):
        self.check()
        sock = getattr(connection, "sock", None)
        if sock is not None:
            sock.settimeout(min(MAX_IO_SECONDS, self.deadline - monotonic()))


class _BoundedConnection:
    """Read-only command surface with deadline and aggregate work accounting."""
    def __init__(self, connection: Any, budget: _Budget):
        self.connection = connection
        self.budget = budget

    def _call(self, name: str, *args, **kwargs):
        self.budget.timeout(self.connection)
        result = getattr(self.connection, name)(*args, **kwargs)
        self.budget.check()
        return result

    def list(self):
        return self._call("list")

    def select(self, mailbox, *, readonly):
        return self._call("select", mailbox, readonly=readonly)

    def response(self, name):
        return self._call("response", name)

    def uid(self, operation, *args):
        if operation == "search":
            self.budget.charge("searches", 1, MAX_SEARCHES_PER_CALL, "search_call_cap_exceeded")
        elif operation == "fetch":
            self.budget.charge("fetches", 1, MAX_FETCHES_PER_CALL, "fetch_call_cap_exceeded")
        else:
            raise _CollectionError("imap_operation_rejected")
        return self._call("uid", operation, *args)

    def logout(self):
        if self.budget.error or monotonic() >= self.budget.deadline:
            # Do not issue another potentially blocking command after the cap.
            # Local socket close is not IMAP CLOSE (which can expunge mail).
            sock = getattr(self.connection, "sock", None)
            if sock is not None and hasattr(sock, "close"):
                sock.close()
            return
        return self._call("logout")


def _default_conn_factory(*, host: str, account: str, tls: bool, readonly: bool, _budget: _Budget | None = None):
    """Connect using Hermes' supported configured email adapter, lazily."""
    _validate_profile()
    if host != IMAP_HOST or account != ACCOUNT or tls is not True or readonly is not True:
        raise _CollectionError("imap_scope_rejected")
    connection = None
    phase = "import_environment_loader"
    try:
        from hermes_cli.send_cmd import _load_hermes_env
        phase = "import_gateway_config"
        from gateway.config import Platform, load_gateway_config
        phase = "import_email_adapter"
        from plugins.platforms.email.adapter import EmailAdapter

        phase = "load_environment"
        _load_hermes_env()
        phase = "load_configuration"
        config = load_gateway_config(strict=True)
        phase = "validate_configuration"
        platform_config = config.platforms.get(Platform.EMAIL)
        if platform_config is None or not platform_config.enabled:
            raise _CollectionError("imap_not_configured")
        phase = "initialize_adapter"
        adapter = EmailAdapter(platform_config)
        phase = "validate_adapter_scope"
        if (
            adapter._address != ACCOUNT
            or adapter._imap_host != IMAP_HOST
            or adapter._imap_security != "tls"
            or adapter._imap_tls_verify is not True
        ):
            raise _CollectionError("imap_scope_rejected")
        if _budget is not None:
            _budget.check()
        phase = "connect"
        connection = adapter._connect_imap()
        if _budget is not None:
            _budget.timeout(connection)
        phase = "login"
        status, _ = connection.login(adapter._address, adapter._password)
        if _budget is not None:
            _budget.check()
        if status != "OK":
            raise _CollectionError("imap_login_failed")
        return connection
    except _CollectionError as exc:
        exc.source_health = exc.source_health or {
            "phase": phase,
            "error_class": {
                "imap_not_configured": "configuration_missing",
                "imap_scope_rejected": "policy_rejected",
                "imap_login_failed": "server_rejected",
            }.get(exc.code, "adapter_error"),
        }
        if connection is not None:
            with suppress(Exception):
                connection.sock.close()
        raise
    except Exception as exc:
        if connection is not None:
            with suppress(Exception):
                connection.sock.close()
        # Never propagate configuration, network or authentication details.
        raise _CollectionError("imap_connect_failed", source_health={
            "phase": phase, "error_class": _error_class(exc),
        }) from None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _status_ok(response: Any) -> bool:
    return isinstance(response, (tuple, list)) and len(response) >= 1 and str(response[0]).upper() == "OK"


def _message_ids(value: Any) -> list[str]:
    if value is None or getattr(value, "defects", ()):
        return []
    return _MESSAGE_ID.findall(str(value))


def _single_message_id(value: Any) -> str | None:
    ids = _message_ids(value)
    return ids[0] if len(ids) == 1 and str(value) == ids[0] and len(ids[0]) <= 998 else None


def _validate_profile() -> None:
    home = os.environ.get("HERMES_HOME")
    approved_raw = os.environ.get("ARCHIMEDES_PROFILE_HOME")
    if not approved_raw or not ACCOUNT:
        raise _CollectionError("profile_scope_rejected")
    approved = Path(approved_raw)
    if not home or Path(home).expanduser().resolve() != approved.resolve():
        raise _CollectionError("profile_scope_rejected")


def _validate_thread(thread: dict[str, Any]) -> tuple[str, str, str]:
    if thread.get("channel") != "gmail" or thread.get("account") != ACCOUNT:
        raise _CollectionError("thread_scope_rejected")
    thread_id = thread.get("id")
    parent_id = _single_message_id(thread.get("external_thread_id"))
    actor = thread.get("expected_actor")
    if (
        not isinstance(thread_id, str) or not thread_id or len(thread_id) > 256
        or any(ord(char) < 33 for char in thread_id)
        or parent_id is None or not isinstance(actor, str)
        or len(actor) > 254 or _ADDRESS.fullmatch(actor) is None
    ):
        raise _CollectionError("thread_scope_invalid")
    return thread_id, parent_id, actor.casefold()


def _mailbox_name(raw: bytes) -> tuple[set[str], str] | None:
    try:
        line = raw.decode("utf-8", "strict").strip()
    except (AttributeError, UnicodeDecodeError):
        return None
    match = re.fullmatch(r"\(([^)]*)\)\s+(?:\"(?:[^\"\\]|\\.)*\"|NIL)\s+(.+)", line)
    if not match:
        return None
    flags = {part.lower() for part in match.group(1).split()}
    encoded_name = match.group(2).strip()
    if encoded_name.startswith('"') and encoded_name.endswith('"'):
        name = re.sub(r"\\([\\\"])", r"\1", encoded_name[1:-1])
    else:
        name = encoded_name
    return flags, name


def _discover_mailboxes(connection: Any) -> dict[str, str]:
    try:
        response = connection.list()
    except _CollectionError:
        raise
    except Exception as exc:
        raise _CollectionError("imap_list_failed", source_health={
            "phase": "list", "error_class": _error_class(exc),
        }) from None
    if not _status_ok(response) or len(response) < 2 or response[1] is None:
        raise _CollectionError("imap_list_failed")
    rows = response[1]
    if not isinstance(rows, (list, tuple)):
        raise _CollectionError("imap_list_failed")
    sent: list[str] = []
    all_mail: list[str] = []
    inbox: list[str] = []
    for row in rows:
        if not isinstance(row, bytes):
            continue
        parsed = _mailbox_name(row)
        if parsed is None:
            continue
        flags, name = parsed
        if "\\sent" in flags:
            sent.append(name)
        if "\\all" in flags:
            all_mail.append(name)
        if name.upper() == "INBOX":
            inbox.append(name)
    if len(sent) != 1 or len(all_mail) != 1 or len(inbox) != 1:
        raise _CollectionError("imap_scope_discovery_failed")
    if len({sent[0], all_mail[0], inbox[0]}) != 3:
        raise _CollectionError("imap_scope_discovery_failed")
    return {"sent": sent[0], "inbox": inbox[0], "all": all_mail[0]}


def _uidvalidity(connection: Any) -> str:
    try:
        response = connection.response("UIDVALIDITY")
    except _CollectionError:
        raise
    except Exception as exc:
        raise _CollectionError("imap_uidvalidity_failed") from exc
    if not isinstance(response, (tuple, list)) or len(response) < 2:
        raise _CollectionError("imap_uidvalidity_failed")
    values = response[1]
    if not isinstance(values, (tuple, list)) or len(values) != 1:
        raise _CollectionError("imap_uidvalidity_failed")
    value = values[0]
    if isinstance(value, bytes):
        value = value.decode("ascii", "ignore")
    if not str(value).isdigit():
        raise _CollectionError("imap_uidvalidity_failed")
    return str(value)


def _select_readonly(connection: Any, mailbox: str) -> str:
    try:
        # imaplib sends mailbox arguments verbatim; quote only at the wire boundary.
        quoted_mailbox = '"' + mailbox.replace("\\", "\\\\").replace('"', '\\"') + '"'
        selected = connection.select(quoted_mailbox, readonly=True)
    except _CollectionError:
        raise
    except Exception as exc:
        raise _CollectionError("imap_select_failed") from exc
    if not _status_ok(selected):
        raise _CollectionError("imap_select_failed")
    return _uidvalidity(connection)


def _search(connection: Any, criteria: str) -> list[int]:
    try:
        response = connection.uid("search", None, criteria)
    except _CollectionError:
        raise
    except Exception as exc:
        raise _CollectionError("imap_search_failed") from exc
    if not _status_ok(response) or len(response) < 2 or response[1] is None:
        raise _CollectionError("imap_search_failed")
    data = response[1]
    if not isinstance(data, (tuple, list)):
        raise _CollectionError("imap_search_failed")
    if not data or data[0] in (b"", ""):
        return []
    raw = data[0]
    if not isinstance(raw, (str, bytes)) or len(raw) > MAX_SEARCH_RESULTS * 12:
        raise _CollectionError("search_result_cap_exceeded")
    if isinstance(raw, bytes):
        parts = raw.split()
    elif isinstance(raw, str):
        parts = raw.split()
    else:
        raise _CollectionError("imap_search_failed")
    if any(not (part.decode("ascii", "ignore") if isinstance(part, bytes) else part).isdigit() for part in parts):
        raise _CollectionError("imap_search_failed")
    if len(parts) > MAX_SEARCH_RESULTS:
        raise _CollectionError("search_result_cap_exceeded")
    connection.budget.charge("search_results", len(parts), MAX_TOTAL_SEARCH_RESULTS,
                             "aggregate_search_result_cap_exceeded")
    results = sorted({int(part) for part in parts})
    return results


def _message_size(connection: Any, uid: int) -> int:
    response = connection.uid("fetch", str(uid), "(UID RFC822.SIZE)")
    if not _status_ok(response) or len(response) < 2 or not isinstance(response[1], (list, tuple)):
        raise _CollectionError("imap_size_failed")
    metadata = b" ".join(chunk for chunk in response[1] if isinstance(chunk, bytes))
    uid_match = _FETCH_UID.search(metadata)
    sizes = _FETCH_SIZE.findall(metadata)
    if uid_match is None or int(uid_match.group(1)) != uid or len(sizes) != 1:
        raise _CollectionError("imap_size_failed")
    size = int(sizes[0])
    if size > MAX_RAW_MESSAGE_BYTES:
        raise _CollectionError("raw_message_too_large")
    return size


def _fetch(connection: Any, uid: int, section: str) -> tuple[bytes, str | None]:
    size = _message_size(connection, uid) if not section else None
    cap = MAX_HEADER_BYTES if section else MAX_RAW_MESSAGE_BYTES
    limit = cap + 1 if size is None else min(size + 1, cap + 1)
    # Reserve the entire requested literal before I/O, then release unused
    # bytes. Even across threads, requested partial reads cannot exceed budget.
    connection.budget.charge("fetch_bytes", limit, MAX_TOTAL_FETCH_BYTES,
                             "aggregate_fetch_byte_cap_exceeded")
    command = f"(UID BODY.PEEK[{section}]<0.{limit}> FLAGS RFC822.SIZE)"
    try:
        response = connection.uid("fetch", str(uid), command)
    except _CollectionError:
        raise
    except Exception as exc:
        raise _CollectionError("imap_fetch_failed") from exc
    if not _status_ok(response) or len(response) < 2 or response[1] is None:
        raise _CollectionError("imap_fetch_failed")
    chunks = response[1]
    if not isinstance(chunks, (list, tuple)):
        raise _CollectionError("imap_fetch_failed")
    raw_values: list[bytes] = []
    metadata: list[bytes] = []
    for chunk in chunks:
        if isinstance(chunk, tuple) and len(chunk) >= 2:
            if isinstance(chunk[0], bytes):
                metadata.append(chunk[0])
            if isinstance(chunk[1], bytes):
                raw_values.append(chunk[1])
    if len(raw_values) != 1:
        raise _CollectionError("imap_fetch_failed")
    raw = raw_values[0]
    if len(raw) > cap:
        raise _CollectionError("header_too_large" if section else "raw_message_too_large")
    connection.budget.usage["fetch_bytes"] -= limit - len(raw)
    if size is not None and len(raw) != size:
        raise _CollectionError("message_changed_during_fetch")
    uid_match = _FETCH_UID.search(b" ".join(metadata))
    if uid_match is None or int(uid_match.group(1)) != uid:
        raise _CollectionError("imap_fetch_failed")
    flags_match = _FETCH_FLAGS.search(b" ".join(metadata))
    flags = flags_match.group(1).decode("ascii", "replace") if flags_match else None
    return raw, flags


def _parse(raw: bytes) -> Message:
    try:
        return BytesParser(policy=policy.default).parsebytes(raw)
    except Exception as exc:
        raise _CollectionError("message_parse_failed") from exc


def _addresses(message: Message, header: str) -> list[str]:
    return [address.strip().casefold() for _, address in getaddresses(message.get_all(header, [])) if address]


def _plain_body(message: Message) -> str:
    selected: Any = None
    if message.get_content_type().lower() == "text/plain" and message.get_content_disposition() != "attachment":
        selected = message
    else:
        for part in message.walk():
            if part.get_content_type().lower() == "text/plain" and part.get_content_disposition() != "attachment":
                selected = part
                break
    if selected is None:
        return ""
    try:
        content = selected.get_content(errors="strict")
        if isinstance(content, bytes):
            charset = selected.get_content_charset() or "utf-8"
            content = content.decode(charset, "strict")
        return str(content).replace("\r\n", "\n").replace("\r", "\n")
    except Exception:
        # Preserve the event for review, never substitute readable-looking text.
        return ""


def _created_at(message: Message) -> str | None:
    try:
        parsed = parsedate_to_datetime(str(message.get("Date", "")))
        if parsed is None:
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat()
    except (TypeError, ValueError, OverflowError):
        return None


def _dsn_fields(message: Message) -> dict[str, str | None]:
    result: dict[str, str | None] = {"final_recipient": None, "action": None, "status": None, "diagnostic_code": None}
    for part in message.walk():
        if part.get_content_type().lower() != "message/delivery-status":
            continue
        payload = part.get_payload()
        blocks = payload if isinstance(payload, list) else [part]
        for block in blocks:
            for key, header in (("final_recipient", "Final-Recipient"), ("action", "Action"),
                                ("status", "Status"), ("diagnostic_code", "Diagnostic-Code")):
                value = block.get(header) if isinstance(block, Message) else None
                if value is not None and result[key] is None:
                    result[key] = str(value).strip()
        break
    return result


def _is_dsn(message: Message) -> bool:
    return (
        message.get_content_type().lower() == "multipart/report"
        and str(message.get_param("report-type", header="content-type") or "").lower() == "delivery-status"
    ) or any(message.get(header) is not None for header in ("Original-Message-ID", "X-Original-Message-ID"))


def _related(message: Message, parent_id: str) -> tuple[bool, bool]:
    reply_linked = any(
        parent_id in _message_ids(value)
        for header in ("In-Reply-To", "References")
        for value in message.get_all(header, [])
    )
    dsn_linked = any(
        parent_id in _message_ids(value)
        for header in ("Original-Message-ID", "X-Original-Message-ID")
        for value in message.get_all(header, [])
    )
    if _is_dsn(message):
        return dsn_linked or reply_linked, True
    return reply_linked, False


def _quoted_message_id(parent_id: str) -> str:
    # Only the validated ASCII dot-atom subset is supported. Neither IMAP's
    # quote nor escape characters can enter a quoted search argument.
    if _single_message_id(parent_id) is None:
        raise _CollectionError("thread_scope_invalid")
    return f'"{parent_id}"'


def _header_criteria(parent_id: str, after_uid: int = 0) -> str:
    quoted = _quoted_message_id(parent_id)
    relation = (
        f'(OR (OR HEADER In-Reply-To {quoted} HEADER References {quoted}) '
        f'(OR HEADER Original-Message-ID {quoted} HEADER X-Original-Message-ID {quoted}))'
    )
    return f"UID {after_uid + 1}:* {relation}"


def _header_fetch(connection: Any, uid: int) -> tuple[Message, str | None]:
    raw, flags = _fetch(connection, uid, f"HEADER.FIELDS ({HEADER_FIELDS})")
    return _parse(raw), flags


def _cursor_entry(cursor: Any) -> dict[str, Any]:
    if not isinstance(cursor, dict):
        return {}
    return cursor


def _scope_evidence(mailboxes: dict[str, str]) -> dict[str, Any]:
    return {
        "account": ACCOUNT,
        "host": IMAP_HOST,
        "mailboxes": [mailboxes["sent"], mailboxes["inbox"], mailboxes["all"]],
        "read_only": True,
        "body_peek": True,
        "gmail_all_mail_discovered_by_list": True,
        "spam_trash_enabled": False,
        "dsn_search": "exact_top_level_relation_headers_only",
        "dsn_embedded_linkage": "unknown",
        "mailbox_wide_absence_established": False,
    }


def _event(message: Message, *, uid: int, mailbox: str, thread: dict[str, Any], parent_id: str,
           kind: str, body: str, flags: str | None, observed_at: str) -> dict[str, Any]:
    native_id = _single_message_id(message.get("Message-ID"))
    if native_id is None:
        raise _CollectionError("message_id_invalid")
    sender_addresses = _addresses(message, "From")
    actor = sender_addresses[0] if len(sender_addresses) == 1 else None
    direct_ids = _message_ids(message.get("In-Reply-To"))
    direct_parent = direct_ids[0] if len(direct_ids) == 1 else None
    expected_actor = str(thread.get("expected_actor", "")).strip().casefold()
    matched = kind == "reply_candidate" and actor is not None and actor == expected_actor
    headers = {
        "from": sender_addresses,
        "to": _addresses(message, "To"),
        "cc": _addresses(message, "Cc"),
        "subject": str(message.get("Subject", "")),
        "authentication_results": [str(value) for value in message.get_all("Authentication-Results", [])],
        "authentication_assurance": "reported_header_unverified" if message.get_all("Authentication-Results", []) else "not_provided",
        "actor_match_is_identity_or_assent": False,
        "auto_submitted": str(message.get("Auto-Submitted", "")) or None,
        "precedence": str(message.get("Precedence", "")) or None,
        "list_id": str(message.get("List-ID", "")) or None,
        "list_unsubscribe": str(message.get("List-Unsubscribe", "")) or None,
        "x_auto_response_suppress": str(message.get("X-Auto-Response-Suppress", "")) or None,
        "suppression_headers": {key: [str(value) for value in message.get_all(header, [])]
                                for key, header in _SUPPRESSION_HEADERS.items()},
        "flags": flags,
        "uid": uid,
        "mailbox": mailbox,
        "read_only": True,
        "body_peek": True,
        "parent_message_id": parent_id,
        "message_id_exact": native_id,
        "dsn": _dsn_fields(message) if kind == "delivery_status" else None,
    }
    return {
        "event_id": f"gmail:{ACCOUNT}:{native_id}",
        "channel": "gmail",
        "external_event_id": native_id,
        "thread_id": thread["id"],
        "actor_id": actor,
        "in_reply_to": direct_parent,
        "body": body,
        "source_url": None,
        "kind": kind,
        "observed_at": observed_at,
        "created_at": _created_at(message),
        "correlation_status": "matched" if matched else "ambiguous",
        "evidence": headers,
    }


def _collect_thread(connection: Any, thread: dict[str, Any], cursors: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    thread_id, parent_id, expected_actor = _validate_thread(thread)
    checked_at = _now()
    mailboxes = _discover_mailboxes(connection)
    scope = _scope_evidence(mailboxes)
    prior = _cursor_entry(cursors.get(thread_id))
    previous_uidvalidity = prior.get("uidvalidity", {}) if isinstance(prior.get("uidvalidity", {}), dict) else {}
    previous_last_uid = prior.get("last_uid", {}) if isinstance(prior.get("last_uid", {}), dict) else {}
    current_uidvalidity: dict[str, str] = {}
    cursor_reset = bool(prior) and (
        prior.get("account") != ACCOUNT
        or prior.get("parent_message_id") != parent_id
        or prior.get("expected_actor") != expected_actor
        or not previous_uidvalidity
    )
    for name, mailbox in mailboxes.items():
        validity = _select_readonly(connection, mailbox)
        current_uidvalidity[mailbox] = validity
        if mailbox in previous_uidvalidity and str(previous_uidvalidity[mailbox]) != validity:
            cursor_reset = True
    if set(previous_uidvalidity) != set(current_uidvalidity) and previous_uidvalidity:
        cursor_reset = True
    old_last_uid: dict[str, int] = {}
    for mailbox in mailboxes.values():
        try:
            old_last_uid[mailbox] = max(0, int(previous_last_uid.get(mailbox, 0))) if not cursor_reset else 0
        except (TypeError, ValueError):
            old_last_uid[mailbox] = 0

    sent_mailbox = mailboxes["sent"]
    _select_readonly(connection, sent_mailbox)
    original_uids = _search(connection, f'(HEADER Message-ID {_quoted_message_id(parent_id)})')
    original_found = False
    for uid in original_uids:
        message, _ = _header_fetch(connection, uid)
        if _single_message_id(message.get("Message-ID")) == parent_id:
            if _addresses(message, "From") != [ACCOUNT] or _addresses(message, "To") != [expected_actor]:
                raise _CollectionError("original_message_scope_mismatch")
            original_found = True
            break
    if not original_found:
        raise _CollectionError("original_message_not_found")

    events: list[dict[str, Any]] = []
    seen: set[str] = set()
    scanned_max = dict(old_last_uid)
    for key in ("inbox", "all"):
        mailbox = mailboxes[key]
        _select_readonly(connection, mailbox)
        uids = _search(connection, _header_criteria(parent_id, old_last_uid.get(mailbox, 0)))
        for uid in uids:
            scanned_max[mailbox] = max(scanned_max.get(mailbox, 0), uid)
            header_message, header_flags = _header_fetch(connection, uid)
            related, is_dsn = _related(header_message, parent_id)
            if not related:
                continue
            if uid <= old_last_uid.get(mailbox, 0):
                continue
            native_id = _single_message_id(header_message.get("Message-ID"))
            if native_id is None:
                raise _CollectionError("message_id_invalid")
            if native_id in seen:
                continue
            raw, body_flags = _fetch(connection, uid, "")
            message = _parse(raw)
            exact_related, exact_dsn = _related(message, parent_id)
            if not exact_related or _single_message_id(message.get("Message-ID")) != native_id:
                # Header changed between the header and body reads; fail closed.
                raise _CollectionError("message_changed_during_fetch")
            body = _plain_body(message)
            if len(body.encode("utf-8")) > MAX_BODY_BYTES:
                raise _CollectionError("body_too_large")
            kind = "delivery_status" if exact_dsn or is_dsn else "reply_candidate"
            event = _event(message, uid=uid, mailbox=mailbox, thread=thread, parent_id=parent_id,
                           kind=kind, body=body, flags=body_flags if body_flags is not None else header_flags,
                           observed_at=checked_at)
            events.append(event)
            seen.add(native_id)

    cursor = {
        "account": ACCOUNT,
        "parent_message_id": parent_id,
        "expected_actor": expected_actor,
        "uidvalidity": current_uidvalidity,
        "last_uid": scanned_max,
    }
    observation = {
        "thread_id": thread_id,
        "checked_at": checked_at,
        "scope": scope,
        # Standard IMAP HEADER search cannot see a DSN's embedded original
        # Message-ID. Widening to all delivery reports/bodies is not authorized.
        # Keep observed events, but never claim full coverage or advance a
        # cursor on this deliberately incomplete strategy.
        "complete": False,
        "errors": ["dsn_embedded_linkage_unknown"],
        "flags": {
            "cursor_reset": cursor_reset,
            "cursor_advanced": False,
            "reply_header_search_complete": True,
            "deduplicated_by_message_id": True,
            "original_exact_message_found": original_found,
            "uid_search": True,
            "body_peek_only": True,
            "mailbox_flags_preserved": True,
        },
        "pagination": {
            "uid_cursor": True,
            "search_result_cap": MAX_SEARCH_RESULTS,
            "truncated": False,
        },
    }
    return events, cursor, observation


def collect(threads: list[dict], cursors: dict, conn_factory: Callable[..., Any] | None = None) -> dict:
    """Read exact tracked Gmail threads and top-level-linked DSNs, read-only.

    Embedded-only DSNs are not discoverable within this header-only scope:
    observations remain incomplete/UNKNOWN and no new cursor is returned.

    ``conn_factory`` is an injectable connection constructor receiving only
    ``host``, ``account``, ``tls`` and ``readonly``. It must return a logged-in
    IMAP connection. No login, send, STORE, flag mutation, move or delete is
    performed by the collection path itself.
    """
    if not isinstance(threads, list) or not isinstance(cursors, dict):
        return {"events": [], "cursors": {}, "observations": [], "errors": ["input_invalid"]}
    if len(threads) > MAX_THREADS_PER_CALL:
        return {"events": [], "cursors": {}, "observations": [], "errors": ["thread_count_cap_exceeded"]}
    factory = conn_factory or _default_conn_factory
    events: list[dict[str, Any]] = []
    next_cursors: dict[str, dict[str, Any]] = {}
    observations: list[dict[str, Any]] = []
    errors: list[str] = []
    budget = _Budget()
    for thread in threads:
        if not isinstance(thread, dict):
            errors.append("thread_scope_invalid")
            continue
        thread_id = thread.get("id")
        observation: dict[str, Any] = {
            "thread_id": thread_id,
            "checked_at": _now(),
            "scope": {
                "account": ACCOUNT,
                "host": IMAP_HOST,
                "requested_mailboxes": ["INBOX", "Sent-discovered", "Gmail All-discovered"],
                "read_only": True,
                "body_peek": True,
                "spam_trash_enabled": False,
            },
            "complete": False,
            "flags": {
                "uid_search": True,
                "body_peek_only": True,
                "mailbox_flags_preserved": True,
                "cursor_advanced": False,
            },
            "pagination": {
                "uid_cursor": True,
                "search_result_cap": MAX_SEARCH_RESULTS,
                "truncated": False,
            },
            "errors": [],
        }
        connection = None
        phase = "validate_profile"
        try:
            # No configured credential consumer/import or injected connection
            # constructor may run until these local scope gates pass.
            _validate_profile()
            phase = "validate_thread"
            _validate_thread(thread)
            budget.check()
            kwargs = {"host": IMAP_HOST, "account": ACCOUNT, "tls": True, "readonly": True}
            phase = "connect"
            connection = factory(**kwargs, _budget=budget) if conn_factory is None else factory(**kwargs)
            if connection is None:
                raise _CollectionError("imap_connect_failed")
            connection = _BoundedConnection(connection, budget)
            phase = "collect_thread"
            thread_events, cursor, complete_observation = _collect_thread(
                connection, thread, cursors
            )
            events.extend(thread_events)
            if complete_observation["complete"]:
                next_cursors[str(thread_id)] = cursor
            else:
                errors.extend(complete_observation.get("errors", []))
            observations.append(complete_observation)
        except _CollectionError as exc:
            observation["errors"] = [exc.code]
            observation["evidence"] = {"source_health": exc.source_health or {
                "phase": phase,
                "error_class": "policy_rejected" if exc.code == "profile_scope_rejected" else "adapter_error",
            }}
            observations.append(observation)
            errors.append(exc.code)
        except Exception as exc:
            # External adapter and parsing exceptions may contain credentials,
            # message bodies, host details or server responses.
            observation["errors"] = ["imap_collection_failed"]
            observation["evidence"] = {"source_health": {
                "phase": phase, "error_class": _error_class(exc),
            }}
            observations.append(observation)
            errors.append("imap_collection_failed")
        finally:
            if connection is not None:
                with suppress(Exception):
                    connection.logout()
    for observation in observations:
        observation["limits"] = {
            "threads": MAX_THREADS_PER_CALL, "searches": MAX_SEARCHES_PER_CALL,
            "fetches": MAX_FETCHES_PER_CALL, "search_results": MAX_TOTAL_SEARCH_RESULTS,
            "fetch_bytes": MAX_TOTAL_FETCH_BYTES, "raw_message_bytes": MAX_RAW_MESSAGE_BYTES,
            "header_bytes": MAX_HEADER_BYTES, "seconds": MAX_COLLECTION_SECONDS,
            "hard_wall_clock_preemption": False,
        }
        observation["aggregate_usage"] = dict(budget.usage)
    return {"events": events, "cursors": next_cursors, "observations": observations, "errors": errors}
