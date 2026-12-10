"""Offline continuation records with retained evidence, independent of chats.

This is a data layer, not a send/monitoring/authority engine. Reviewed packets
are installed explicitly; source bytes are retained inside the pipeline DB.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


_TABLE = """CREATE TABLE IF NOT EXISTS deal_dossiers (
    opportunity_id TEXT NOT NULL REFERENCES opportunities(id),
    revision INTEGER NOT NULL,
    payload_json TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    captured_at TEXT NOT NULL,
    PRIMARY KEY (opportunity_id, revision)
)"""
_MAX_FILE = 2 * 1024 * 1024
_MAX_PACKET = 24 * 1024 * 1024


def _serialize(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _validate(packet: dict[str, Any]) -> None:
    if not isinstance(packet, dict):
        raise ValueError("dossier_object_required")
    for key in ("id", "buyer", "round", "stage", "summary"):
        if not isinstance(packet.get(key), str) or not packet[key].strip():
            raise ValueError(f"dossier_missing:{key}")
    if not re.fullmatch(r"R-\d{3}", packet["round"]):
        raise ValueError("dossier_round_invalid")
    if not packet["id"].startswith(packet["round"].replace("-", "").lower() + ":"):
        raise ValueError("dossier_id_round_mismatch")
    sections = {
        "offer": ("scope", "price", "deliverables", "acceptance", "exclusions"),
        "contact": ("channels", "identity_limits"),
        "authority": ("grant_lineage", "status", "historical_grant", "current_limits", "consumed_attempts"),
        "continuation": ("next_event", "next_action", "blockers", "buyer_questions", "delivery_plan",
                         "input_data_gates", "completion_acceptance"),
        "work_record": ("id", "version", "status"),
        "economics": (),
    }
    for section, keys in sections.items():
        if not isinstance(packet.get(section), dict) or not packet[section]:
            raise ValueError(f"dossier_missing:{section}")
        for key in keys:
            if key not in packet[section] or packet[section][key] in (None, ""):
                raise ValueError(f"dossier_missing:{section}.{key}")
    for key in ("history", "evidence"):
        if not isinstance(packet.get(key), list) or not packet[key]:
            raise ValueError(f"dossier_missing:{key}")
    def text(value: Any) -> bool:
        return isinstance(value, str) and bool(value.strip())

    def texts(value: Any) -> bool:
        return text(value) or (isinstance(value, list) and bool(value) and all(text(v) for v in value))

    for section, keys in {
        "offer": ("scope",), "contact": ("identity_limits",),
        "authority": ("grant_lineage", "status"),
        "continuation": ("next_event", "next_action", "completion_acceptance"),
        "work_record": ("id", "status"),
    }.items():
        for key in keys:
            if not text(packet[section][key]):
                raise ValueError(f"dossier_text_required:{section}.{key}")
    for section, keys in {
        "offer": ("deliverables", "acceptance", "exclusions"),
        "authority": ("current_limits",),
        "continuation": ("blockers", "buyer_questions", "delivery_plan", "input_data_gates"),
    }.items():
        for key in keys:
            if not texts(packet[section][key]):
                raise ValueError(f"dossier_nonempty_texts_required:{section}.{key}")
    grant = packet["authority"]["historical_grant"]
    if not (texts(grant) or (isinstance(grant, dict) and grant)):
        raise ValueError("dossier_historical_grant_invalid")
    price = packet["offer"]["price"]
    if not (text(price) or (isinstance(price, dict) and price
                           and price.get("amount") not in (None, "")
                           and (text(price.get("currency")) or text(price.get("asset"))))):
        raise ValueError("dossier_price_invalid")
    if any(not isinstance(item, dict) or not text(item.get("event")) for item in packet["history"]):
        raise ValueError("dossier_history_event_required")
    pins = packet.get("evidence_sha256")
    if (not isinstance(pins, dict) or not pins
            or any(not text(path) or not isinstance(pin, str) or not re.fullmatch(r"[0-9a-f]{64}", pin)
                   for path, pin in pins.items())):
        raise ValueError("dossier_review_pins_required")
    channels = packet["contact"]["channels"]
    if not isinstance(channels, list):
        raise ValueError("dossier_channels_invalid")
    if "contacted" in packet["stage"].lower() and not channels:
        raise ValueError("dossier_contacted_channel_required")
    seen = set()
    for channel in channels:
        if not isinstance(channel, dict):
            raise ValueError("dossier_channel_object_required")
        name = channel.get("channel")
        if not isinstance(name, str) or not name or name in seen:
            raise ValueError("dossier_duplicate_or_invalid_channel")
        seen.add(name)
        for key in ("account", "external_thread_id"):
            if not isinstance(channel.get(key), str) or not channel[key].strip():
                raise ValueError(f"dossier_missing:channel.{key}")
        actor = channel.get("expected_actor")
        if actor is not None and not isinstance(actor, str):
            raise ValueError("dossier_actor_invalid")


def _capture(packet: dict[str, Any], roots: list[Path]) -> dict[str, Any]:
    result = copy.deepcopy(packet)
    _validate(result)
    evidence = []
    for value in result["evidence"]:
        if not isinstance(value, str):
            raise ValueError("evidence_path_required")
        path = Path(value).expanduser()
        resolved = path.resolve(strict=True)
        if (not path.is_absolute() or path.is_symlink()
                or not any(resolved.is_relative_to(root) for root in roots)
                or resolved.suffix.lower() not in {".json", ".md", ".txt", ".py", ".csv"}):
            raise ValueError("evidence_outside_allowed_roots_or_type")
        if resolved.stat().st_size > _MAX_FILE:
            raise ValueError("evidence_file_too_large")
        data = resolved.read_bytes()
        if len(data) > _MAX_FILE:
            raise ValueError("evidence_file_too_large")
        if _digest(data) != result["evidence_sha256"].get(value):
            raise ValueError("evidence_review_hash_mismatch")
        evidence.append({"source_path": str(path), "sha256": _digest(data),
                         "content": data.decode("utf-8"), "bytes": len(data)})
    result["evidence"] = evidence
    result["schema_version"] = 1
    _decode_evidence(result)
    if len(_serialize(result).encode("utf-8")) > _MAX_PACKET:
        raise ValueError("dossier_too_large")
    return result


def _latest(connection: sqlite3.Connection, opportunity_id: str) -> sqlite3.Row | None:
    exists = connection.execute("SELECT 1 FROM sqlite_master WHERE name='deal_dossiers'").fetchone()
    if not exists:
        return None
    return connection.execute(
        "SELECT * FROM deal_dossiers WHERE opportunity_id=? ORDER BY revision DESC LIMIT 1",
        (opportunity_id,),
    ).fetchone()


def _binding(connection: sqlite3.Connection, packet: dict[str, Any], key: str) -> None:
    if packet["id"] != key:
        raise ValueError("dossier_identity_mismatch")
    opportunity = connection.execute("SELECT id,round FROM opportunities WHERE id=?", (key,)).fetchone()
    if opportunity is None or opportunity["round"] != packet["round"]:
        raise ValueError("dossier_identity_mismatch")
    registry = {row["id"]: row for row in connection.execute(
        "SELECT * FROM threads WHERE opportunity_id=?", (key,))}
    expected_ids = {f"{key}:{item['channel']}" for item in packet["contact"]["channels"]}
    if set(registry) != expected_ids:
        raise ValueError("dossier_thread_conflict")
    for channel in packet["contact"]["channels"]:
        actual = registry[f"{key}:{channel['channel']}"]
        for field in ("channel", "account", "external_thread_id", "anchor_id", "expected_actor"):
            if actual[field] != channel.get(field):
                raise ValueError("dossier_thread_conflict")


def install_dossiers(connection: sqlite3.Connection, payload: dict[str, Any],
                     evidence_roots: list[Path]) -> dict[str, Any]:
    """Prevalidate all evidence, then atomically add revisions and missing records.

    Existing monitoring flags, cursors, metadata, queue, observations and events
    are not modified. New threads are explicitly unmonitored. No source imports,
    network, credential loading or scheduler calls occur.
    """
    if not isinstance(payload, dict) or payload.get("schema_version") != 1 or not isinstance(payload.get("dossiers"), list):
        raise ValueError("dossier_input_schema")
    roots = [Path(root).expanduser().resolve(strict=True) for root in evidence_roots]
    packets = [_capture(packet, roots) for packet in payload["dossiers"]]
    ids = [packet["id"] for packet in packets]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("dossier_empty_or_duplicate_ids")
    installed = unchanged = 0
    now = datetime.now(timezone.utc).isoformat()
    if connection.in_transaction:
        raise ValueError("dossier_install_requires_idle_transaction")
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(_TABLE)
        for packet in packets:
            key = packet["id"]
            encoded = _serialize(packet)
            digest = _digest(encoded.encode("utf-8"))
            old = _latest(connection, key)
            if old:
                for retained in connection.execute("SELECT * FROM deal_dossiers WHERE opportunity_id=?", (key,)):
                    prior = _decode(retained)
                    _binding(connection, prior, key)
                if old["payload_sha256"] == digest:
                    unchanged += 1
                    continue
            connection.execute(
                """INSERT INTO opportunities
                   (id,buyer,round,stage,grant_lineage,source_url,scheduling_status,
                    metadata_json,created_at,updated_at) VALUES (?,?,?,?,?,?,'excluded','{}',?,?)
                   ON CONFLICT(id) DO UPDATE SET buyer=excluded.buyer,
                   source_url=excluded.source_url,updated_at=excluded.updated_at""",
                (key, packet["buyer"], packet["round"], packet["stage"],
                 packet["authority"]["grant_lineage"], packet.get("source_url", ""), now, now),
            )
            for channel in packet["contact"]["channels"]:
                tid = f"{key}:{channel['channel']}"
                existing = connection.execute("SELECT * FROM threads WHERE id=?", (tid,)).fetchone()
                if existing:
                    if (existing["opportunity_id"] != key or existing["channel"] != channel["channel"]
                            or existing["external_thread_id"] != channel["external_thread_id"]
                            or existing["account"] != channel["account"]
                            or existing["anchor_id"] != channel.get("anchor_id")
                            or existing["expected_actor"] != channel.get("expected_actor")):
                        raise ValueError("dossier_thread_conflict")
                else:
                    connection.execute(
                        """INSERT INTO threads (id,opportunity_id,channel,account,external_thread_id,
                           anchor_id,expected_actor,monitor_enabled,metadata_json,created_at,updated_at)
                           VALUES (?,?,?,?,?,?,?,0,'{}',?,?)""",
                        (tid, key, channel["channel"], channel["account"], channel["external_thread_id"],
                         channel.get("anchor_id"), channel.get("expected_actor"), now, now),
                    )
            revision = old["revision"] + 1 if old else 1
            _binding(connection, packet, key)
            connection.execute("INSERT INTO deal_dossiers VALUES (?,?,?,?,?)",
                               (key, revision, encoded, digest, now))
            installed += 1
    return {"installed": installed, "unchanged": unchanged, "ids": ids,
            "new_threads_monitoring": False, "external_actions": 0}


def open_readonly(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def _decode_evidence(packet: dict[str, Any]) -> None:
    paths = set()
    for item in packet["evidence"]:
        if (not isinstance(item, dict) or not isinstance(item.get("content"), str)
                or type(item.get("bytes")) is not int or not isinstance(item.get("source_path"), str)
                or not isinstance(item.get("sha256"), str)):
            raise ValueError("dossier_evidence_shape_invalid")
        path = item["source_path"]
        if path in paths:
            raise ValueError("dossier_evidence_duplicate")
        paths.add(path)
        data = item["content"].encode("utf-8")
        if (len(data) != item["bytes"] or _digest(data) != item["sha256"]
                or item["sha256"] != packet["evidence_sha256"].get(path)):
            raise ValueError("dossier_evidence_hash_mismatch")
    if paths != set(packet["evidence_sha256"]):
        raise ValueError("dossier_evidence_pin_set_mismatch")


def _decode(row: sqlite3.Row) -> dict[str, Any]:
    raw = row["payload_json"]
    if _digest(raw.encode("utf-8")) != row["payload_sha256"]:
        raise ValueError("dossier_payload_hash_mismatch")
    packet = json.loads(raw)
    _validate(packet)
    if packet["id"] != row["opportunity_id"]:
        raise ValueError("dossier_identity_mismatch")
    _decode_evidence(packet)
    return packet


def resume(connection: sqlite3.Connection, opportunity_id: str) -> dict[str, Any]:
    row = _latest(connection, opportunity_id)
    if row is None:
        raise KeyError("dossier_not_found")
    packet = _decode(row)
    _binding(connection, packet, opportunity_id)
    threads = [dict(item) for item in connection.execute(
        "SELECT * FROM threads WHERE opportunity_id=? ORDER BY id", (opportunity_id,))]
    events = [dict(item) for item in connection.execute(
        "SELECT e.* FROM events e JOIN threads t ON e.thread_id=t.id "
        "WHERE t.opportunity_id=? ORDER BY observed_at,event_id", (opportunity_id,))]
    observations = []
    for thread in threads:
        latest = connection.execute("SELECT * FROM observations WHERE thread_id=? ORDER BY id DESC LIMIT 1",
                                    (thread["id"],)).fetchone()
        observations.append({"thread_id": thread["id"], "latest_attempt": dict(latest) if latest else None})
        thread["monitor_enabled"] = bool(thread["monitor_enabled"])
    return {"dossier": packet, "revision": row["revision"], "captured_at": row["captured_at"],
            "payload_sha256": row["payload_sha256"], "threads": threads, "events": events,
            "observations": observations, "notice": "Snapshot plus currently stored inbound evidence; not a fresh inbox check. "
            "Enrollment is not active monitoring. Recheck live authority/stop before any effect; this read grants none."}


def check_dossiers(connection: sqlite3.Connection) -> dict[str, Any]:
    ids = [row[0] for row in connection.execute("SELECT id FROM opportunities ORDER BY id")]
    missing, errors, rows = [], [], []
    revisions_checked = 0
    for key in ids:
        row = _latest(connection, key)
        if row is None:
            missing.append(key)
            continue
        for retained in connection.execute("SELECT * FROM deal_dossiers WHERE opportunity_id=? ORDER BY revision", (key,)):
            revisions_checked += 1
            try:
                packet = _decode(retained)
                _binding(connection, packet, key)
                if retained["revision"] == row["revision"]:
                    rows.append({"id": key, "buyer": packet["buyer"], "stage": packet["stage"],
                                 "next_action": packet["continuation"]["next_action"],
                                 "evidence_count": len(packet["evidence"]), "revision": row["revision"]})
            except (ValueError, KeyError, TypeError) as exc:
                errors.append({"id": key, "revision": retained["revision"], "error": type(exc).__name__})
    return {"ok": bool(ids) and not missing and not errors, "opportunities": len(ids), "dossiers": len(rows),
            "revisions_checked": revisions_checked, "empty_database": not ids,
            "missing_dossiers": missing, "errors": errors, "rows": rows,
            "scope": "All retained revisions: embedded-byte integrity, exact registry binding and structural coverage; not business truth or current authority."}
