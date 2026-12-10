from __future__ import annotations

import json
import sqlite3
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS opportunities (
    id TEXT PRIMARY KEY,
    buyer TEXT NOT NULL,
    round TEXT NOT NULL DEFAULT '',
    stage TEXT NOT NULL DEFAULT 'unknown',
    grant_lineage TEXT NOT NULL DEFAULT '',
    source_url TEXT NOT NULL DEFAULT '',
    scheduling_status TEXT NOT NULL DEFAULT 'excluded',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS threads (
    id TEXT PRIMARY KEY,
    opportunity_id TEXT NOT NULL,
    channel TEXT NOT NULL,
    account TEXT NOT NULL,
    external_thread_id TEXT NOT NULL,
    anchor_id TEXT,
    expected_actor TEXT,
    anchor_created_at TEXT,
    monitor_enabled INTEGER NOT NULL DEFAULT 0,
    cursor_json TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY,
    channel TEXT NOT NULL,
    external_event_id TEXT NOT NULL,
    thread_id TEXT NOT NULL,
    actor_id TEXT,
    in_reply_to TEXT,
    body TEXT NOT NULL,
    source_url TEXT NOT NULL DEFAULT '',
    kind TEXT NOT NULL,
    correlation_status TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    created_at TEXT,
    evidence_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'pending',
    acknowledged_run_id TEXT,
    acknowledged_at TEXT
);
CREATE TABLE IF NOT EXISTS observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id TEXT NOT NULL,
    checked_at TEXT NOT NULL,
    scope_json TEXT NOT NULL DEFAULT '{}',
    complete INTEGER NOT NULL,
    evidence_json TEXT NOT NULL DEFAULT '{}',
    errors_json TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS dispatch_runs (
    run_id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    fingerprint TEXT,
    source_errors_json TEXT NOT NULL DEFAULT '[]',
    model_wake TEXT NOT NULL DEFAULT 'not_requested',
    metadata_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS events_status_idx ON events(status, observed_at);
CREATE INDEX IF NOT EXISTS observations_thread_idx ON observations(thread_id, id);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _unjson(value: str | None, default: Any) -> Any:
    if not value:
        return default
    return json.loads(value)


def _row(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


class DealDeskStore:
    """Small transactional index; raw source evidence remains outside this DB."""

    def __init__(self, path: str | Path):
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(str(self.path), timeout=10.0)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")

    def initialize(self) -> None:
        self.connection.executescript(SCHEMA)
        columns = {row["name"] for row in self.connection.execute("PRAGMA table_info(threads)")}
        if "monitor_enabled" not in columns:
            self.connection.execute(
                "ALTER TABLE threads ADD COLUMN monitor_enabled INTEGER NOT NULL DEFAULT 0"
            )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()

    def table_names(self) -> set[str]:
        rows = self.connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        return {row["name"] for row in rows}

    def _require_initialized(self) -> None:
        if "opportunities" not in self.table_names():
            raise RuntimeError("deal desk store is not initialized")

    def upsert_opportunity(self, record: Mapping[str, Any]) -> bool:
        self._require_initialized()
        now = _now()
        record_id = str(record["id"])
        existing = self.connection.execute(
            "SELECT 1 FROM opportunities WHERE id = ?", (record_id,)
        ).fetchone()
        values = (
            record_id,
            str(record.get("buyer", "")),
            str(record.get("round", "")),
            str(record.get("stage", "unknown")),
            str(record.get("grant_lineage", "")),
            str(record.get("source_url", "")),
            str(record.get("scheduling_status", "excluded")),
            _json(record.get("metadata", {})),
            now,
            now,
        )
        self.connection.execute(
            """INSERT INTO opportunities
               (id,buyer,round,stage,grant_lineage,source_url,scheduling_status,
                metadata_json,created_at,updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(id) DO UPDATE SET
                 buyer=excluded.buyer, round=excluded.round, stage=excluded.stage,
                 grant_lineage=excluded.grant_lineage, source_url=excluded.source_url,
                 scheduling_status=excluded.scheduling_status,
                 metadata_json=excluded.metadata_json, updated_at=excluded.updated_at""",
            values,
        )
        self.connection.commit()
        return existing is None

    def upsert_thread(self, record: Mapping[str, Any]) -> bool:
        self._require_initialized()
        now = _now()
        thread_id = str(record["id"])
        existing = self.connection.execute(
            "SELECT 1 FROM threads WHERE id = ?", (thread_id,)
        ).fetchone()
        values = (
            thread_id,
            str(record["opportunity_id"]),
            str(record["channel"]),
            str(record.get("account", "")),
            str(record["external_thread_id"]),
            record.get("anchor_id"),
            record.get("expected_actor"),
            record.get("anchor_created_at"),
            int(bool(record.get("monitor_enabled", False))),
            _json(record.get("cursor", {})) if record.get("cursor") is not None else None,
            _json(record.get("metadata", {})),
            now,
            now,
        )
        self.connection.execute(
            """INSERT INTO threads
               (id,opportunity_id,channel,account,external_thread_id,anchor_id,
                expected_actor,anchor_created_at,monitor_enabled,cursor_json,metadata_json,created_at,updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(id) DO UPDATE SET
                 opportunity_id=excluded.opportunity_id, channel=excluded.channel,
                 account=excluded.account, external_thread_id=excluded.external_thread_id,
                 anchor_id=excluded.anchor_id, expected_actor=excluded.expected_actor,
                 anchor_created_at=excluded.anchor_created_at,
                 monitor_enabled=excluded.monitor_enabled,
                 metadata_json=excluded.metadata_json, updated_at=excluded.updated_at""",
            values,
        )
        self.connection.commit()
        return existing is None

    def get_opportunity(self, record_id: str) -> dict[str, Any] | None:
        row = _row(self.connection.execute(
            "SELECT * FROM opportunities WHERE id = ?", (record_id,)
        ).fetchone())
        if row:
            row["metadata"] = _unjson(row.pop("metadata_json"), {})
        return row

    def list_opportunities(self) -> list[dict[str, Any]]:
        rows = self.connection.execute("SELECT * FROM opportunities ORDER BY id").fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["metadata"] = _unjson(item.pop("metadata_json"), {})
            result.append(item)
        return result

    def list_threads(self, *, eligible_only: bool = False) -> list[dict[str, Any]]:
        query = "SELECT * FROM threads"
        if eligible_only:
            query += " WHERE monitor_enabled = 1"
        rows = self.connection.execute(query + " ORDER BY id").fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["cursor"] = _unjson(item.pop("cursor_json"), None)
            item["metadata"] = _unjson(item.pop("metadata_json"), {})
            result.append(item)
        return result

    def get_cursor(self, thread_id: str) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT cursor_json FROM threads WHERE id = ?", (thread_id,)
        ).fetchone()
        return _unjson(row["cursor_json"], None) if row else None

    def list_observations(self) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT * FROM observations ORDER BY id"
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["scope"] = _unjson(item.pop("scope_json"), {})
            item["evidence"] = _unjson(item.pop("evidence_json"), {})
            item["errors"] = _unjson(item.pop("errors_json"), [])
            item["complete"] = bool(item["complete"])
            result.append(item)
        return result

    def list_events(self, status: str | None = None) -> list[dict[str, Any]]:
        if status is None:
            rows = self.connection.execute(
                "SELECT * FROM events ORDER BY observed_at, event_id"
            ).fetchall()
        else:
            rows = self.connection.execute(
                "SELECT * FROM events WHERE status = ? ORDER BY observed_at, event_id",
                (status,),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["evidence"] = _unjson(item.pop("evidence_json"), {})
            result.append(item)
        return result

    def pending_events(self) -> list[dict[str, Any]]:
        return self.list_events("pending")

    def pipeline_summary(self) -> dict[str, Any]:
        threads = {row["id"]: row for row in self.list_threads()}
        pending = self.pending_events()
        opportunities = self.list_opportunities()
        for opportunity in opportunities:
            events = [event for event in pending
                      if threads.get(event["thread_id"], {}).get("opportunity_id") == opportunity["id"]]
            opportunity["inbound_status"] = (
                "reply_candidate_needs_review" if any(event["kind"] == "reply_candidate" for event in events)
                else "delivery_status_needs_review" if events else "no_pending_event"
            )
            opportunity["pending_event_ids"] = [event["event_id"] for event in events]
        return {"opportunities": opportunities, "pending_count": len(pending)}

    def apply_collection(self, result: Mapping[str, Any], *, commit: bool = True) -> None:
        """Atomically apply events, observations and only complete cursors."""
        self._require_initialized()
        if not commit and not self.connection.in_transaction:
            raise RuntimeError("collection_transaction_required")
        events = list(result.get("events", []))
        observations = list(result.get("observations", []))
        cursors = dict(result.get("cursors", {}))
        with self.connection if commit else nullcontext():
            for event in events:
                self.connection.execute(
                    """INSERT OR IGNORE INTO events
                       (event_id,channel,external_event_id,thread_id,actor_id,in_reply_to,
                        body,source_url,kind,correlation_status,observed_at,created_at,
                        evidence_json,status)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        str(event["event_id"]), str(event["channel"]),
                        str(event["external_event_id"]), str(event["thread_id"]),
                        event.get("actor_id"), event.get("in_reply_to"),
                        str(event.get("body", "")), str(event.get("source_url", "")),
                        str(event["kind"]), str(event["correlation_status"]),
                        str(event["observed_at"]), event.get("created_at"),
                        _json(event.get("evidence", {})), "pending",
                    ),
                )
            for observation in observations:
                thread_id = str(observation["thread_id"])
                complete = bool(observation.get("complete", False))
                self.connection.execute(
                    """INSERT INTO observations
                       (thread_id,checked_at,scope_json,complete,evidence_json,errors_json)
                       VALUES (?,?,?,?,?,?)""",
                    (
                        thread_id, str(observation["checked_at"]),
                        _json(observation.get("scope", {})), int(complete),
                        _json(observation.get("evidence", {})),
                        _json(observation.get("errors", [])),
                    ),
                )
                if complete and thread_id in cursors:
                    self.connection.execute(
                        "UPDATE threads SET cursor_json = ?, updated_at = ? WHERE id = ?",
                        (_json(cursors[thread_id]), _now(), thread_id),
                    )

    def ack_event(self, event_id: str, run_id: str) -> None:
        with self.connection:
            row = self.connection.execute(
                "SELECT status FROM events WHERE event_id = ?", (event_id,)
            ).fetchone()
            if row is None:
                raise KeyError(event_id)
            self.connection.execute(
                """UPDATE events SET status='acknowledged', acknowledged_run_id=?,
                   acknowledged_at=? WHERE event_id=? AND status='pending'""",
                (run_id, _now(), event_id),
            )

    def start_dispatch(self, run_id: str, fingerprint: str | None = None) -> None:
        with self.connection:
            self.connection.execute(
                """INSERT INTO dispatch_runs
                   (run_id,started_at,status,fingerprint) VALUES (?,?,?,?)""",
                (run_id, _now(), "running", fingerprint),
            )

    def finish_dispatch(
        self,
        run_id: str,
        status: str,
        *,
        fingerprint: str | None = None,
        source_errors: Iterable[str] = (),
        model_wake: str = "not_requested",
        metadata: Mapping[str, Any] | None = None,
    ) -> None:
        with self.connection:
            self.connection.execute(
                """UPDATE dispatch_runs SET finished_at=?, status=?, fingerprint=?,
                   source_errors_json=?, model_wake=?, metadata_json=? WHERE run_id=?""",
                (
                    _now(), status, fingerprint, _json(list(source_errors)), model_wake,
                    _json(metadata or {}), run_id,
                ),
            )

    def list_dispatch_runs(self) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT * FROM dispatch_runs ORDER BY started_at, run_id"
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["source_errors"] = _unjson(item.pop("source_errors_json"), [])
            item["metadata"] = _unjson(item.pop("metadata_json"), {})
            result.append(item)
        return result

    def outbound_attempt_count(self) -> int:
        """V1–V3 intentionally has no outbound-attempt table or command."""
        return 0
