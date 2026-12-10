"""Public, read-only Colony comment collection for Deal Desk.

The adapter deliberately accepts a fetch function so tests and callers can
control transport. Its default transport is invoked only during ``collect``.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import ssl
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any, Callable
from urllib.parse import urlsplit

ORIGIN = "https://thecolony.cc"
COLONY_ACCOUNT = os.environ.get("ARCHIMEDES_COLONY_ACCOUNT", "")
PAGE_SIZE = 100
MAX_PAGES = 5
MAX_COMMENTS = PAGE_SIZE * MAX_PAGES
MAX_COMMENT_DETAILS = 100
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
BODY_CAP = 32 * 1024
MAX_THREADS = 16
MAX_REQUESTS = 64
MAX_TOTAL_BYTES = 8 * 1024 * 1024
MAX_TOTAL_SECONDS = 60

_UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
_TRANSPORT_CODES = {
    "COLONY_ORIGIN_REJECTED",
    "COLONY_RESPONSE_LIMIT",
    "COLONY_INVALID_JSON",
    "COLONY_FETCH_ERROR",
    "COLONY_REQUEST_LIMIT",
    "COLONY_BYTE_LIMIT",
    "COLONY_TIME_LIMIT",
    "COLONY_REDIRECT_REJECTED",
}


class _AdapterError(Exception):
    def __init__(self, code: str, *, source_health: dict[str, Any] | None = None):
        super().__init__(code)
        self.code = code
        self.source_health = source_health


def _transport_health(error: Exception, phase: str) -> dict[str, Any]:
    """Return fixed categories, never exception text, URLs, headers or bodies."""
    health: dict[str, Any] = {"phase": phase}
    if isinstance(error, urllib.error.HTTPError):
        health["error_class"] = "http_error"
        if type(error.code) is int and 100 <= error.code <= 599:
            health["http_status"] = error.code
        return health
    if isinstance(error, urllib.error.URLError):
        if not isinstance(error.reason, Exception):
            health["error_class"] = "url_error"
            return health
        error = error.reason
    categories = (
        (ssl.SSLCertVerificationError, "tls_verification_error"),
        (ssl.SSLError, "tls_error"), (socket.gaierror, "dns_error"),
        (TimeoutError, "timeout"), (ConnectionError, "connection_error"),
        (PermissionError, "permission_error"), (OSError, "os_error"),
    )
    health["error_class"] = next(
        (code for cls, code in categories if isinstance(error, cls)),
        "unexpected_error",
    )
    return health


class _CallBudget:
    """One resource envelope shared by every context and detail request."""

    def __init__(self, fetch_json):
        self.fetch_json = fetch_json
        self.deadline = time.monotonic() + MAX_TOTAL_SECONDS
        self.requests = 0
        self.bytes_read = 0

    def remaining_seconds(self):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise _AdapterError("COLONY_TIME_LIMIT")
        return remaining

    def fetch(self, url):
        self.remaining_seconds()
        if self.requests >= MAX_REQUESTS:
            raise _AdapterError("COLONY_REQUEST_LIMIT")
        if self.bytes_read >= MAX_TOTAL_BYTES:
            raise _AdapterError("COLONY_BYTE_LIMIT")
        self.requests += 1
        if self.fetch_json is None:
            payload = _default_fetch_json(url, self)
        else:
            payload = self.fetch_json(url)
            # Injected transports return decoded JSON, so their byte budget is
            # its serialized size. The default transport counts actual bytes.
            self.bytes_read += len(json.dumps(payload).encode("utf-8"))
        self.remaining_seconds()
        if self.bytes_read > MAX_TOTAL_BYTES:
            raise _AdapterError("COLONY_BYTE_LIMIT")
        return payload


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _is_uuid(value: Any) -> bool:
    if not isinstance(value, str) or not _UUID_RE.fullmatch(value):
        return False
    try:
        uuid.UUID(value)
    except (ValueError, AttributeError):
        return False
    return True


class _SameOriginRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Even same-origin redirects would hide extra requests from the
        # aggregate budget and leave the exact tracked API path.
        raise _AdapterError("COLONY_REDIRECT_REJECTED")


def _default_fetch_json(url: str, budget: _CallBudget | None = None) -> Any:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc.lower() != "thecolony.cc":
        raise _AdapterError("COLONY_ORIGIN_REJECTED")
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "DealDesk-Colony-Reader/1"},
        method="GET",
    )
    phase = "build_opener"
    try:
        opener = urllib.request.build_opener(_SameOriginRedirectHandler())
        timeout = min(20, budget.remaining_seconds()) if budget else 20
        phase = "http_open"
        with opener.open(request, timeout=timeout) as response:
            phase = "http_read"
            final = urlsplit(response.geturl())
            if final.scheme != "https" or final.netloc.lower() != "thecolony.cc":
                raise _AdapterError("COLONY_ORIGIN_REJECTED")
            remaining = MAX_TOTAL_BYTES - budget.bytes_read if budget else MAX_RESPONSE_BYTES
            limit = min(MAX_RESPONSE_BYTES, remaining)
            chunks = []
            size = 0
            while True:
                if budget:
                    budget.remaining_seconds()
                chunk = response.read1(min(64 * 1024, limit - size + 1))
                if budget:
                    budget.bytes_read += len(chunk)
                    budget.remaining_seconds()
                    if budget.bytes_read > MAX_TOTAL_BYTES:
                        raise _AdapterError("COLONY_BYTE_LIMIT")
                size += len(chunk)
                if size > MAX_RESPONSE_BYTES:
                    raise _AdapterError("COLONY_RESPONSE_LIMIT")
                if not chunk:
                    break
                chunks.append(chunk)
            raw = b"".join(chunks)
    except _AdapterError:
        raise
    except Exception as error:
        health = _transport_health(error, phase)
        if isinstance(error, urllib.error.HTTPError):
            # HTTPError owns a response even though __enter__ was never reached.
            error.close()
        raise _AdapterError("COLONY_FETCH_ERROR", source_health=health) from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise _AdapterError("COLONY_RESPONSE_LIMIT")
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise _AdapterError("COLONY_INVALID_JSON", source_health={
            "phase": "decode_json", "error_class": "invalid_json",
        }) from None


def _actor_id(comment: dict[str, Any]) -> Any:
    actor = comment.get("author_id")
    if actor is None:
        actor = comment.get("user_id")
    author = comment.get("author")
    if actor is None and isinstance(author, dict):
        actor = author.get("id")
    return actor


def _is_deleted(comment: dict[str, Any]) -> bool:
    return bool(comment.get("deleted") or comment.get("is_deleted") or comment.get("deleted_at"))


def _thread_id(thread: Any) -> str | None:
    if isinstance(thread, dict) and isinstance(thread.get("id"), str):
        return thread["id"]
    return None


def _parse_thread(thread: Any) -> tuple[str, str, str, str, str | None]:
    if not isinstance(thread, dict):
        raise _AdapterError("COLONY_INVALID_THREAD")
    required = ("id", "account", "external_thread_id", "anchor_id")
    if any(not isinstance(thread.get(key), str) or not thread[key] for key in required):
        raise _AdapterError("COLONY_INVALID_THREAD")
    if thread.get("channel") != "colony" or thread["account"] != COLONY_ACCOUNT:
        raise _AdapterError("COLONY_INVALID_THREAD")
    post_id = thread["external_thread_id"]
    anchor_id = thread["anchor_id"]
    expected_actor = thread.get("expected_actor")
    if not all(_is_uuid(value) for value in (post_id, anchor_id)) or (
        expected_actor is not None and not _is_uuid(expected_actor)
    ):
        raise _AdapterError("COLONY_INVALID_THREAD")
    return thread["id"], thread["account"], post_id, anchor_id, expected_actor


def _page_url(post_id: str, offset: int) -> str:
    return f"{ORIGIN}/api/v1/posts/{post_id}/context?limit={PAGE_SIZE}&offset={offset}"


def _read_context(
    post_id: str,
    fetch_json: Callable[[str], Any],
) -> tuple[list[dict[str, Any]], int, int]:
    collected: list[dict[str, Any]] = []
    expected_count: int | None = None
    offset = 0
    pages = 0
    while True:
        if pages >= MAX_PAGES or len(collected) >= MAX_COMMENTS:
            raise _AdapterError("COLONY_INCOMPLETE_CONTEXT")
        try:
            payload = fetch_json(_page_url(post_id, offset))
        except _AdapterError as error:
            if error.code in _TRANSPORT_CODES:
                raise
            raise _AdapterError("COLONY_FETCH_ERROR") from None
        except Exception as error:
            raise _AdapterError("COLONY_FETCH_ERROR", source_health=_transport_health(
                error, "context_fetch",
            )) from None
        if not isinstance(payload, dict):
            raise _AdapterError("COLONY_MALFORMED_RESPONSE")
        comments = payload.get("comments")
        count = payload.get("comment_count")
        truncated = payload.get("comments_truncated")
        if (
            not isinstance(comments, list)
            or isinstance(count, bool)
            or not isinstance(count, int)
            or count < 0
            or not isinstance(truncated, bool)
            or len(comments) > PAGE_SIZE
        ):
            raise _AdapterError("COLONY_MALFORMED_RESPONSE")
        if expected_count is None:
            expected_count = count
        elif count != expected_count:
            raise _AdapterError("COLONY_INCOMPLETE_CONTEXT")
        for item in comments:
            if not isinstance(item, dict):
                raise _AdapterError("COLONY_MALFORMED_RESPONSE")
            comment_id = item.get("id")
            parent_id = item.get("parent_id")
            if (
                "parent_id" not in item
                or not _is_uuid(comment_id)
                or (parent_id is not None and not _is_uuid(parent_id))
            ):
                raise _AdapterError("COLONY_MALFORMED_RESPONSE")
            if _is_deleted(item):
                raise _AdapterError("COLONY_DELETED_COMMENT")
        collected.extend(comments)
        pages += 1
        offset += len(comments)
        if len(collected) > MAX_COMMENTS:
            raise _AdapterError("COLONY_INCOMPLETE_CONTEXT")
        if offset == expected_count:
            if truncated or len({item["id"] for item in collected}) != expected_count:
                raise _AdapterError("COLONY_INCOMPLETE_CONTEXT")
            return collected, expected_count, pages
        if offset > expected_count or not truncated or not comments:
            raise _AdapterError("COLONY_INCOMPLETE_CONTEXT")


def _descendants(
    comments: list[dict[str, Any]], anchor_id: str
) -> list[dict[str, Any]]:
    by_id: dict[str, dict[str, Any]] = {}
    for item in comments:
        comment_id = item["id"]
        if comment_id in by_id:
            # Duplicate UUIDs can arise at page boundaries; conflicting copies
            # make ancestry and body selection ambiguous, so fail closed.
            if by_id[comment_id] != item:
                raise _AdapterError("COLONY_CONFLICTING_COMMENT")
        else:
            by_id[comment_id] = item
    anchor = by_id.get(anchor_id)
    if anchor is None:
        raise _AdapterError("COLONY_ANCHOR_MISSING")
    if anchor.get("parent_id") is not None:
        raise _AdapterError("COLONY_ANCHOR_INVALID")

    # Parent references are part of the complete comment context. A missing
    # parent could conceal a descendant chain, so do not treat it as no reply.
    for item in by_id.values():
        parent_id = item.get("parent_id")
        if parent_id is not None and parent_id not in by_id:
            raise _AdapterError("COLONY_INCOMPLETE_CONTEXT")

    children: dict[str, list[dict[str, Any]]] = {}
    for item in by_id.values():
        parent_id = item.get("parent_id")
        if parent_id is not None:
            children.setdefault(parent_id, []).append(item)

    result: list[dict[str, Any]] = []
    visited = {anchor_id}
    frontier = [anchor_id]
    while frontier:
        parent_id = frontier.pop(0)
        for child in children.get(parent_id, []):
            child_id = child["id"]
            if child_id not in visited:
                visited.add(child_id)
                result.append(child)
                frontier.append(child_id)
    return result


def _load_comment_detail(
    post_id: str,
    context_comment: dict[str, Any],
    fetch_json: Callable[[str], Any],
) -> dict[str, Any]:
    comment_id = context_comment["id"]
    try:
        payload = fetch_json(f"{ORIGIN}/api/v1/comments/{comment_id}")
    except _AdapterError as error:
        if error.code in _TRANSPORT_CODES:
            raise
        raise _AdapterError("COLONY_FETCH_ERROR") from None
    except Exception as error:
        raise _AdapterError("COLONY_FETCH_ERROR", source_health=_transport_health(
            error, "detail_fetch",
        )) from None
    if not isinstance(payload, dict):
        raise _AdapterError("COLONY_MALFORMED_RESPONSE")
    if _is_deleted(payload):
        raise _AdapterError("COLONY_DELETED_COMMENT")
    if (
        payload.get("id") != comment_id
        or payload.get("post_id") != post_id
        or payload.get("parent_id") != context_comment.get("parent_id")
    ):
        raise _AdapterError("COLONY_COMMENT_MISMATCH")
    if not _is_uuid(_actor_id(payload)):
        raise _AdapterError("COLONY_MALFORMED_RESPONSE")
    return payload


def _body(comment: dict[str, Any]) -> str:
    value = comment.get("safe_text")
    if not isinstance(value, str):
        value = comment.get("body")
    if not isinstance(value, str):
        raise _AdapterError("COLONY_MALFORMED_RESPONSE")
    try:
        encoded = value.encode("utf-8")
    except UnicodeEncodeError:
        raise _AdapterError("COLONY_MALFORMED_RESPONSE") from None
    if len(encoded) > BODY_CAP:
        raise _AdapterError("COLONY_BODY_LIMIT")
    return value


def _created_at(comment: dict[str, Any]) -> str | None:
    value = comment.get("created_at")
    if value is None:
        return None
    if not isinstance(value, str):
        raise _AdapterError("COLONY_MALFORMED_RESPONSE")
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise _AdapterError("COLONY_MALFORMED_RESPONSE") from None
    return value


def _cursor_seen(value: Any) -> set[str]:
    if value is None:
        return set()
    if not isinstance(value, dict):
        raise _AdapterError("COLONY_INVALID_CURSOR")
    values = value.get("seen_event_ids", [])
    if not isinstance(values, list) or any(not _is_uuid(item) for item in values):
        raise _AdapterError("COLONY_INVALID_CURSOR")
    return set(values)


def _cursor_fingerprints(value: Any) -> dict[str, str]:
    fingerprints = value.get("event_fingerprints", {}) if value else {}
    if not isinstance(fingerprints, dict) or any(
        not _is_uuid(key) or not isinstance(digest, str)
        or re.fullmatch(r"[0-9a-f]{64}", digest) is None
        for key, digest in fingerprints.items()
    ):
        raise _AdapterError("COLONY_INVALID_CURSOR")
    return fingerprints


def collect(
    threads: list[dict],
    cursors: dict,
    fetch_json: Callable[[str], Any] | None = None,
) -> dict:
    """Collect candidate replies from exact, tracked Colony post contexts.

    Only the fixed HTTPS public API is read. A failed or incomplete thread has
    no returned cursor, preventing callers from advancing past unseen events.
    """
    budget = _CallBudget(fetch_json)
    fetch = budget.fetch
    if not isinstance(threads, list) or not isinstance(cursors, dict):
        return {
            "events": [],
            "cursors": {},
            "observations": [],
            "errors": ["COLONY_INVALID_INPUT"],
        }
    events: list[dict[str, Any]] = []
    next_cursors: dict[str, dict[str, Any]] = {}
    observations: list[dict[str, Any]] = []
    errors: list[str] = []
    observed_at = _now()
    processed_ids: set[str] = set()

    if len(threads) > MAX_THREADS:
        return {
            "events": [], "cursors": {}, "errors": ["COLONY_THREAD_LIMIT"],
            "observations": [{
                "thread_id": _thread_id(thread), "checked_at": observed_at,
                "scope": {"origin": ORIGIN, "read_only": True, "public_get_only": True},
                "complete": False, "errors": ["COLONY_THREAD_LIMIT"],
                "flags": {"threads_requested": len(threads), "thread_limit": MAX_THREADS},
                "evidence": {"threads_requested": len(threads), "thread_limit": MAX_THREADS},
            } for thread in threads],
        }

    for thread in threads:
        local_id = _thread_id(thread)
        revised_events: list[dict[str, Any]] = []
        missing_events: list[str] = []
        scope: dict[str, Any] = {
            "origin": ORIGIN,
            "read_only": True,
            "public_get_only": True,
            "authenticated": False,
        }
        try:
            budget.remaining_seconds()
            thread_id, account, post_id, anchor_id, expected_actor = _parse_thread(thread)
            scope.update({"post_id": post_id, "anchor_id": anchor_id, "account": account})
            if thread_id in processed_ids:
                raise _AdapterError("COLONY_DUPLICATE_THREAD")
            processed_ids.add(thread_id)
            old_cursor = cursors.get(thread_id)
            seen = _cursor_seen(old_cursor)
            prior_fingerprints = _cursor_fingerprints(old_cursor)
            if old_cursor is not None and (
                old_cursor.get("post_id") != post_id or old_cursor.get("anchor_id") != anchor_id
            ):
                raise _AdapterError("COLONY_CURSOR_SCOPE_MISMATCH")
            comments, comment_count, pages = _read_context(post_id, fetch)
            target_replies = _descendants(comments, anchor_id)
            missing_events = sorted(seen - {reply["id"] for reply in target_replies})
            if missing_events:
                raise _AdapterError("COLONY_SEEN_EVENT_MISSING")
            if len(target_replies) > MAX_COMMENT_DETAILS:
                raise _AdapterError("COLONY_INCOMPLETE_CONTEXT")
            pending_events: list[dict[str, Any]] = []
            fingerprints: dict[str, str] = {}
            for reply in target_replies:
                source_comment = reply
                actor_id = _actor_id(reply)
                if not _is_uuid(actor_id):
                    source_comment = _load_comment_detail(post_id, reply, fetch)
                    actor_id = _actor_id(source_comment)
                if not _is_uuid(actor_id):
                    raise _AdapterError("COLONY_MALFORMED_RESPONSE")
                body = _body(source_comment)
                created_at = _created_at(source_comment)
                event_uuid = reply["id"]
                edited_at = source_comment.get("edited_at") or source_comment.get("admin_edited_at")
                pending_events.append(
                    {
                        "event_id": f"colony:{account}:{event_uuid}",
                        "channel": "colony",
                        "external_event_id": event_uuid,
                        "thread_id": thread_id,
                        "actor_id": actor_id,
                        "in_reply_to": reply.get("parent_id"),
                        "body": body,
                        "source_url": f"{ORIGIN}/post/{post_id}#comment-{event_uuid}",
                        "kind": "reply_candidate",
                        "observed_at": observed_at,
                        "created_at": created_at,
                        "correlation_status": "matched" if actor_id == expected_actor else "ambiguous",
                        "evidence": {
                            "scope": "exact_tracked_post_and_anchor_descendant",
                            "public_read_only": True,
                            "actor_match": actor_id == expected_actor,
                            "actor_identity_field": "public_comment_detail.author.id" if source_comment is not reply else "context_author_uuid",
                            "edited_at": edited_at if isinstance(edited_at, str) else None,
                        },
                    }
                )
                event = pending_events[-1]
                fingerprint_data = {
                    "context": reply, "detail": source_comment,
                    "event": {key: value for key, value in event.items() if key != "observed_at"},
                }
                digest = hashlib.sha256(json.dumps(
                    fingerprint_data, sort_keys=True, ensure_ascii=True
                ).encode("utf-8")).hexdigest()
                fingerprints[event_uuid] = digest
                if event_uuid in seen:
                    pending_events.pop()
                    prior_digest = prior_fingerprints.get(event_uuid)
                    if prior_digest != digest:
                        event["evidence"]["revision"] = {
                            "prior_fingerprint": prior_digest,
                            "current_fingerprint": digest,
                            "reason": "baseline_missing" if prior_digest is None else "evidence_changed",
                            "store_update_required": True,
                        }
                        revised_events.append(event)
            if revised_events:
                # The frozen store API deduplicates stable IDs, not revisions.
                # Persist revised evidence in the observation instead of
                # claiming a new event or silently overwriting the original.
                raise _AdapterError("COLONY_EVENT_REVISION_UNRESOLVED")
            budget.remaining_seconds()
            events.extend(pending_events)
            next_cursors[thread_id] = {
                "post_id": post_id,
                "anchor_id": anchor_id,
                "comment_count": comment_count,
                "covered_comments": len(comments),
                "seen_event_ids": sorted(seen | {event["external_event_id"] for event in pending_events}),
                "event_fingerprints": fingerprints,
            }
            observations.append(
                {
                    "thread_id": thread_id,
                    "checked_at": observed_at,
                    "scope": scope,
                    "complete": True,
                    "flags": {
                        "pages_read": pages,
                        "covered_comments": len(comments),
                        "comment_count": comment_count,
                        "pagination_complete": True,
                        "anchor_found": True,
                        "read_only": True,
                    },
                }
            )
        except _AdapterError as error:
            errors.append(error.code)
            observations.append(
                {
                    "thread_id": local_id,
                    "checked_at": observed_at,
                    "scope": scope,
                    "complete": False,
                    "errors": [error.code],
                    "evidence": {
                        "revised_events": revised_events,
                        "missing_event_ids": missing_events,
                        **({"source_health": error.source_health} if error.source_health is not None else {}),
                    },
                    "flags": {
                        "read_only": True, "pagination_complete": False,
                        "revised_events": revised_events,
                        "missing_event_ids": missing_events,
                    },
                }
            )
        except Exception:
            # Keep exceptions from injected transports and malformed input
            # generic; never expose exception text, URLs with query data, or
            # transport implementation details to the caller.
            errors.append("COLONY_FETCH_ERROR")
            observations.append(
                {
                    "thread_id": local_id,
                    "checked_at": observed_at,
                    "scope": scope,
                    "complete": False,
                    "errors": ["COLONY_FETCH_ERROR"],
                    "flags": {"read_only": True, "pagination_complete": False},
                }
            )
    return {
        "events": events,
        "cursors": next_cursors,
        "observations": observations,
        "errors": errors,
    }
