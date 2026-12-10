from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any, Iterable, Mapping

from .store import DealDeskStore


_ROUND_RE = re.compile(r"R[-_]?\d{3}", re.IGNORECASE)
_RECORD_KEYS = (
    "pitches", "entries", "buyer_records", "proposed_quotes", "opportunities", "deals", "proposals",
    "records", "items", "leads",
)


def _first(record: Mapping[str, Any], *keys: str, default: Any = "") -> Any:
    for key in keys:
        value = record.get(key)
        if value not in (None, ""):
            return value
    return default


def _round(payload: Mapping[str, Any], path: Path) -> str:
    candidate = _first(payload, "round", "round_id", "round_name")
    if candidate:
        match = _ROUND_RE.search(str(candidate))
        if match:
            return f"R-{match.group(0)[-3:]}"
        return str(candidate)
    match = _ROUND_RE.search(str(path))
    return f"R-{match.group(0)[-3:]}" if match else "UNKNOWN"


def _records(payload: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    for key in _RECORD_KEYS:
        values = payload.get(key)
        if isinstance(values, list):
            return [item for item in values if isinstance(item, Mapping)]
    if isinstance(payload.get("pipeline"), list):
        return [item for item in payload["pipeline"] if isinstance(item, Mapping)]
    if any(key in payload for key in ("buyer", "buyer_name", "buyer_key", "organization")):
        return [payload]
    return []


def _grant_lineage(round_name: str, payload: Mapping[str, Any], record: Mapping[str, Any]) -> str:
    explicit = _first(record, "grant_lineage", "grant", default="")
    if isinstance(explicit, Mapping):
        explicit = _first(explicit, "id", "name", default="")
    if explicit:
        return str(explicit)
    return f"historical-{round_name}"


def _stage(record: Mapping[str, Any]) -> str:
    return str(_first(record, "stage", "status", "lifecycle", default="unknown")).lower()


def _buyer(record: Mapping[str, Any]) -> str:
    value = _first(
        record, "buyer", "buyer_name", "buyer_key", "organization", "company", "name",
        default="",
    )
    if isinstance(value, Mapping):
        value = _first(value, "name", "display_name", "id", default="unknown-buyer")
    if not value:
        value = f"unverified:{_first(record, 'id', 'quote_id', default='opportunity')}"
    return str(value)


def _source(record: Mapping[str, Any]) -> str:
    value = _first(record, "source_url", "source", "public_invitation", "url", "link")
    return str(value) if not isinstance(value, Mapping) else str(_first(value, "url", "href"))


def _recipient(record: Mapping[str, Any]) -> str:
    value = _first(record, "to", "recipient", "email", "contact", "buyer_email")
    if isinstance(value, Mapping):
        value = _first(value, "email", "address", "id")
    return str(value)


def _channel(record: Mapping[str, Any]) -> str:
    value = str(_first(record, "channel", "transport", "platform", "source_channel", default="gmail"))
    value = value.lower()
    if "colony" in value:
        return "colony"
    return "gmail"


def _linked_evidence(path: Path, reference: Any) -> dict[str, Any]:
    """Read only a bounded sibling receipt, never arbitrary imported paths."""
    if not isinstance(reference, str) or Path(reference).name != reference:
        return {}
    target = path.parent / reference
    if target.is_symlink() or not target.is_file() or target.stat().st_size > 262144:
        return {}
    value = json.loads(target.read_text(encoding="utf-8"))
    return dict(value) if isinstance(value, Mapping) else {}


def _thread_from_record(
    opportunity_id: str, record: Mapping[str, Any], round_name: str
) -> dict[str, Any] | None:
    channel = _channel(record)
    if channel == "colony":
        external = _first(record, "post_id", "post_uuid", "external_thread_id", "thread_id")
        if not external:
            return None
        return {
            "id": f"{opportunity_id}:colony",
            "opportunity_id": opportunity_id,
            "channel": "colony",
            "account": os.environ.get("ARCHIMEDES_COLONY_ACCOUNT", ""),
            "external_thread_id": str(external),
            "anchor_id": _first(record, "anchor_id", "comment_id", "own_comment_id", default=None),
            "expected_actor": _first(record, "expected_actor", "buyer_user_id", "buyer_id", default=None),
            "anchor_created_at": _first(record, "anchor_created_at", default=None),
            "monitor_enabled": False,
            "metadata": {"imported_round": round_name},
        }
    external = _first(record, "message_id", "external_thread_id", "parent_message_id", "intent_message_id")
    recipient = _recipient(record)
    if not external and not recipient:
        return None
    account = str(_first(record, "from", "account", default=os.environ.get("ARCHIMEDES_EMAIL_ACCOUNT", "")))
    monitor_enabled = (
        record.get("monitor_enrolled") is True
        and bool(external)
        and bool(recipient)
        and account.casefold() == os.environ.get("ARCHIMEDES_EMAIL_ACCOUNT", "")
        and not any(marker in _stage(record) for marker in ("failed", "bounce", "stopped", "revoked"))
    )
    return {
        "id": f"{opportunity_id}:gmail",
        "opportunity_id": opportunity_id,
        "channel": "gmail",
        "account": account,
        "external_thread_id": str(external or ""),
        "expected_actor": recipient or None,
        "monitor_enabled": monitor_enabled,
        "metadata": {"imported_round": round_name, "eligibility_basis": "exact_outbound_artifact_and_recipient" if monitor_enabled else "not_authorized_for_monitoring"},
    }


def import_ledgers(store: DealDeskStore, paths: Iterable[str | Path]) -> dict[str, int]:
    """Import known historical shapes idempotently, without scheduling or sending."""
    stats = {
        "files_read": 0,
        "records_seen": 0,
        "opportunities_created": 0,
        "opportunities_updated": 0,
        "threads_created": 0,
        "threads_updated": 0,
        "records_skipped": 0,
    }
    for raw_path in paths:
        path = Path(raw_path)
        source_bytes = path.read_bytes()
        payload = json.loads(source_bytes)
        if not isinstance(payload, Mapping):
            raise ValueError(f"ledger is not an object: {path.name}")
        stats["files_read"] += 1
        round_name = _round(payload, path)
        grant_default = _grant_lineage(round_name, payload, payload)
        for record in _records(payload):
            record = dict(record)
            receipt = _linked_evidence(path, record.get("sent_reconciliation"))
            if (receipt.get("sent_target_verified") is True
                    and receipt.get("message_id_preserved") is True
                    and receipt.get("observed_message_id") == receipt.get("expected_message_id")
                    and receipt.get("to") == _recipient(record)):
                record.setdefault("message_id", receipt["observed_message_id"])
            stats["records_seen"] += 1
            raw_id = _first(record, "buyer_key", "id", "pitch_id", "deal_id", "opportunity_id", "key")
            if not raw_id:
                stats["records_skipped"] += 1
                continue
            round_key = round_name.lower().replace("-", "")
            opportunity_id = f"{round_key}:{raw_id}"
            metadata = {
                "import_source": str(path),
                "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
                "raw_id": str(raw_id),
                "record": dict(record),
            }
            opportunity = {
                "id": opportunity_id,
                "buyer": _buyer(record),
                "round": round_name,
                "stage": _stage(record),
                "grant_lineage": _grant_lineage(round_name, payload, record) or grant_default,
                "source_url": _source(record),
                "scheduling_status": "excluded",
                "metadata": metadata,
            }
            if store.upsert_opportunity(opportunity):
                stats["opportunities_created"] += 1
            else:
                stats["opportunities_updated"] += 1
            thread = _thread_from_record(opportunity_id, record, round_name)
            if thread:
                if store.upsert_thread(thread):
                    stats["threads_created"] += 1
                else:
                    stats["threads_updated"] += 1
        recovery = payload.get("colony_contact_recovery")
        if isinstance(recovery, Mapping) and recovery.get("opportunity_id"):
            receipt = _linked_evidence(path, recovery.get("receipt"))
            verified = (
                recovery.get("exact_public_readback_verified") is True
                and receipt.get("public_readback_verified") is True
                and receipt.get("comment_id") == recovery.get("comment_id")
                and receipt.get("username") == recovery.get("account") == os.environ.get("ARCHIMEDES_COLONY_ACCOUNT", "")
                and bool(receipt.get("post_id"))
            )
            recovery_opportunity = str(recovery["opportunity_id"])
            recovery_id = recovery_opportunity + ":colony"
            recovery_thread = {
                "id": recovery_id,
                "opportunity_id": recovery_opportunity,
                "channel": "colony",
                "account": str(recovery.get("account", os.environ.get("ARCHIMEDES_COLONY_ACCOUNT", ""))),
                "external_thread_id": str(receipt.get("post_id", recovery.get("post_id", ""))),
                "anchor_id": recovery.get("comment_id"),
                "expected_actor": None,
                "monitor_enabled": verified,
                "metadata": {"historical_contact_recovery": True, "identity": "unresolved"},
            }
            if store.upsert_thread(recovery_thread):
                stats["threads_created"] += 1
            else:
                stats["threads_updated"] += 1
    return stats
