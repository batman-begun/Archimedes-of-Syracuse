"""Bounded Deal Desk control; no scheduler, collectors or model calls.

Only initialize() creates state. Keep this SQLite control file outside Git.
Operator transitions are separate from owner-fenced work. STOPPED/EXPIRED
are terminal. Counters reserve admissions, not tokens, money or actual calls.

Parent integration order: claim -> admit_poll -> reconcile previous pending ack
-> guard before each source -> commit transaction-only collection writes ->
monitor(store.pending_events(), exact execution_id=...) -> release in finally.
On any RuntimeDenied, the monitor script must exit NONZERO with generic error,
not print a new sentinel (native cron would treat changed text as model input).
The native job must use zero tools, local deliveries and finite repeat. Keep its
monitor hash intact: app reservations assume Hermes' native exact-output gate;
this module cannot stop inference after the script returns or bound a paid
transport's retries/tokens. Parent must verify the native job/hash/execution
binding and own pause/cancel/expiry cleanup. Never use this as a second daemon.
"""
from __future__ import annotations

import json
import math
import sqlite3
import time
import uuid
from contextlib import closing, contextmanager
from pathlib import Path


_NO_TOKEN = object()


class RuntimeDenied(RuntimeError):
    """Missing, stale, stopped, corrupt or over-budget control: fail closed."""


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)


def _positive(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


class RuntimeControl:
    """One durable control file and a finite, fenced collection-owner lease."""

    def __init__(self, path, *, clock=time.time):
        self.path = Path(path)
        self.clock = clock

    def initialize(self, *, job_id, expires_at, max_polls,
                   max_model_admissions, max_batch_attempts=2):
        if (not isinstance(job_id, str) or not job_id or ":" in job_id
                or not _positive(expires_at) or expires_at <= self.clock()
                or any(type(v) is not int or v <= 0 for v in
                       (max_polls, max_model_admissions, max_batch_attempts))):
            raise ValueError("invalid finite control limits")
        # Exclusive creation, including an existing terminal/corrupt file.
        try:
            fd = self.path.open("xb")
        except FileExistsError:
            raise RuntimeDenied("control_exists") from None
        fd.close()
        self.path.chmod(0o600)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("CREATE TABLE control (singleton INTEGER PRIMARY KEY CHECK(singleton=1), data TEXT NOT NULL)")
            conn.execute("INSERT INTO control VALUES (1, ?)", (_json({
                "version": 1, "state": "PAUSED", "job_id": job_id,
                "expires_at": expires_at, "max_polls": max_polls,
                "max_model_admissions": max_model_admissions,
                "max_batch_attempts": max_batch_attempts, "polls": 0,
                "model_admissions": 0, "owner": None,
                "pending": None, "last_ack": None,
            }),))

    @contextmanager
    def _locked(self):
        conn = None
        try:
            conn = sqlite3.connect(self.path.absolute().as_uri() + "?mode=rw",
                                   uri=True, timeout=2, isolation_level=None)
            conn.execute("PRAGMA synchronous=FULL")
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT data FROM control WHERE singleton=1 AND length(CAST(data AS BLOB))<=65536").fetchone()
            data = _strict_json(row[0])
            if (not _positive(data["expires_at"])
                    or not math.isfinite(self.clock())
                    or any(type(data[k]) is not int or data[k] <= 0 for k in
                           ("max_polls", "max_model_admissions", "max_batch_attempts"))
                    or any(type(data[k]) is not int or not 0 <= data[k] <= data[limit]
                           for k, limit in (("polls", "max_polls"), ("model_admissions", "max_model_admissions")))):
                raise RuntimeDenied("invalid_control")
            if data["version"] != 1 or data["state"] not in {"ACTIVE", "PAUSED", "STOPPED", "EXPIRED"}:
                raise RuntimeDenied("invalid_control")
            if data["state"] not in {"STOPPED", "EXPIRED"} and self.clock() >= data["expires_at"]:
                data.update(state="EXPIRED", owner=None)
            baseline = _json(data)
            try:
                yield data
            except BaseException:
                # Preserve expiry, but no partially performed mutation.
                conn.execute("UPDATE control SET data=? WHERE singleton=1", (baseline,))
                conn.commit()
                raise
            else:
                conn.execute("UPDATE control SET data=? WHERE singleton=1", (_json(data),))
                conn.commit()
        except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, IndexError):
            raise RuntimeDenied("control_unavailable") from None
        finally:
            if conn is not None:
                conn.close()

    def snapshot(self):
        with self._locked() as data:
            return json.loads(_json(data))

    def transition(self, state):
        if state not in {"ACTIVE", "PAUSED", "STOPPED"}:
            raise ValueError("invalid operator transition")
        with self._locked() as data:
            if data["state"] in {"STOPPED", "EXPIRED"}:
                if state != data["state"]:
                    raise RuntimeDenied("terminal_control")
                return
            if data["state"] != state:
                data.update(state=state, owner=None)

    def _require(self, data, token=_NO_TOKEN):
        if data["state"] != "ACTIVE":
            raise RuntimeDenied("inactive_control")
        if token is not _NO_TOKEN:
            if not isinstance(token, str) or not token:
                raise RuntimeDenied("owner_token_required")
            owner = data["owner"]
            if not owner or owner["token"] != token or self.clock() >= owner["until"]:
                raise RuntimeDenied("owner_fenced")

    def claim(self, owner, *, lease_seconds):
        if not isinstance(owner, str) or not owner or not _positive(lease_seconds):
            raise ValueError("invalid owner lease")
        with self._locked() as data:
            self._require(data)
            if data["owner"] and self.clock() < data["owner"]["until"]:
                raise RuntimeDenied("owner_busy")
            token = uuid.uuid4().hex
            data["owner"] = {"name": owner, "token": token,
                             "until": min(data["expires_at"], self.clock() + lease_seconds)}
            return token

    def release(self, token):
        with self._locked() as data:
            if data["owner"] and data["owner"]["token"] == token:
                data["owner"] = None

    def guard(self, token):
        if not isinstance(token, str) or not token:
            raise RuntimeDenied("owner_token_required")
        with self._locked() as data:
            self._require(data, token)

    def admit_poll(self, token):
        exhausted = False
        number = 0
        with self._locked() as data:
            self._require(data, token)
            if data["polls"] >= data["max_polls"]:
                data.update(state="EXPIRED", owner=None, reason="poll_cap")
                exhausted = True
            else:
                data["polls"] += 1
                number = data["polls"]
        if exhausted:
            raise RuntimeDenied("poll_cap")
        return number

    def commit(self, token, connection, write):
        """Run transaction-only write(conn); stop/expiry fenced before COMMIT.

        The callback MUST NOT commit, rollback, close, or change transaction mode.
        In particular, do not pass store.apply_collection (it commits internally).
        Source collection happens outside this transaction, with guard() before
        each source call. Lock order is pipeline then control; operator stop only
        needs control. A stop during callback rolls back all pipeline writes.
        """
        self.guard(token)
        if connection.in_transaction:
            raise RuntimeDenied("pipeline_already_in_transaction")
        connection.execute("BEGIN IMMEDIATE")
        try:
            value = write(connection)
            if not connection.in_transaction:
                raise RuntimeDenied("callback_ended_transaction")
            with self._locked() as data:
                self._require(data, token)
                connection.commit()
            return value
        except BaseException:
            connection.rollback()
            raise

    def acknowledge(self, token, connection, *, readback):
        """Read native proof, then ack the whole batch; unknown returns False.

        readback(job_id, execution_id) must be a trusted read-only reader such as
        read_cron_receipt bound to the explicit owning profile. Never feed model
        assertions into it. Reconcile BEFORE preparing a retry generation. Source
        cursors are neither read nor changed here. Control is committed AFTER
        pipeline ack; a crash in between retains pending for manual reconciliation
        (no inferred success or automatic loss). Only pending rows can be acked.
        """
        self.guard(token)
        batch = self.snapshot()["pending"]
        if not batch or not batch.get("execution_id"):
            return False
        try:
            receipt = readback(batch["job_id"], batch["execution_id"])
        except Exception:
            return False
        proof = verify_ack(batch, receipt)
        if proof is None:
            return False
        self.guard(token)
        if connection.in_transaction:
            raise RuntimeDenied("pipeline_already_in_transaction")
        connection.execute("BEGIN IMMEDIATE")
        try:
            from datetime import datetime, timezone
            stamp = datetime.fromtimestamp(self.clock(), timezone.utc).isoformat()
            records = []
            for event_id in batch["event_ids"]:
                cursor = connection.execute("SELECT * FROM events WHERE event_id=? AND status='pending'", (event_id,))
                found = cursor.fetchone()
                if found is None:
                    raise RuntimeDenied("pending_event_mismatch")
                event = dict(zip((column[0] for column in cursor.description), found))
                if "evidence_json" in event:
                    event["evidence"] = _strict_json(event["evidence_json"])
                records.append({k: event[k] for k in batch["record_keys"][event_id]})
            if _digest(_json(records)) != batch["digest"]:
                raise RuntimeDenied("pending_content_mismatch")
            for event_id in batch["event_ids"]:
                row = connection.execute(
                    "UPDATE events SET status='acknowledged', acknowledged_run_id=?, acknowledged_at=? "
                    "WHERE event_id=? AND status='pending'",
                    (batch["execution_id"], stamp, event_id))
                if row.rowcount != 1:
                    raise RuntimeDenied("pending_event_mismatch")
            with self._locked() as data:
                self._require(data, token)
                if data["pending"] != batch:
                    raise RuntimeDenied("batch_fenced")
                connection.commit()
                data.update(pending=None, last_ack=proof)
            return True
        except BaseException:
            connection.rollback()
            raise

    def monitor(self, token, events=(), *, errors=(), execution_id=None):
        """Reserve changed-output/model admission before emitting <=6500 UTF-8 bytes.

        Call once after admit_poll; events are the STORE'S durable pending queue,
        not just freshly collected events. A pending batch stays frozen; later
        events wait. Pass the exact current native execution id for later ack.
        Unknown/failed model results are retried on later polls by generation,
        independent of Hermes' pre-model monitor hash. No model call is made here.
        """
        from itertools import islice
        from .monitor import EVENT_FIELDS
        incoming = list(islice(events, 21))
        codes = list(islice(errors, 21))
        if len(incoming) > 20 or len(codes) > 20:
            raise RuntimeDenied("monitor_input_cap")
        if any(not isinstance(e, dict) or not isinstance(e.get("event_id"), str)
               or not e["event_id"] for e in incoming):
            raise RuntimeDenied("invalid_events")
        if len({e["event_id"] for e in incoming}) != len(incoming):
            raise RuntimeDenied("duplicate_event_ids")
        if any(not isinstance(e, str) or not e or len(e) > 128
               or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_:-." for c in e)
               for e in codes):
            raise RuntimeDenied("invalid_source_codes")
        records = sorted(({k: e[k] for k in EVENT_FIELDS if k in e}
                          for e in incoming), key=lambda e: e["event_id"])
        reason = None
        output = ""
        with self._locked() as data:
            self._require(data, token)
            if data["polls"] == 0 or data.get("monitor_poll") == data["polls"]:
                raise RuntimeDenied("poll_not_admitted")
            pending = json.loads(_json(data["pending"]))
            if pending:
                selected = [e for e in records if e["event_id"] in pending["event_ids"]]
                if _digest(_json(selected)) != pending["digest"]:
                    raise RuntimeDenied("pending_content_mismatch")
                if pending["generation"] >= data["max_batch_attempts"]:
                    data.update(state="PAUSED", owner=None, reason="batch_retry_cap")
                    reason = "batch_retry_cap"
                else:
                    pending["generation"] += 1
                    pending["execution_id"] = execution_id
            elif records:
                pending = {"nonce": uuid.uuid4().hex, "digest": _digest(_json(records)),
                           "event_ids": [e["event_id"] for e in records], "generation": 1,
                           "job_id": data["job_id"], "execution_id": execution_id,
                           "created_at": self.clock(),
                           "record_keys": {e["event_id"]: sorted(e) for e in records}}
                selected = records
            else:
                selected = []
            if reason is None:
                batch = ({k: v for k, v in pending.items() if k not in {"created_at", "record_keys"}}
                         if pending else None)
                output = _json({"status": "source_unknown" if codes else
                                "pending_events" if pending else "healthy_empty",
                                "batch": batch, "events": selected, "errors": sorted(set(codes))})
                if len(output.encode("utf-8")) > 6500:
                    raise RuntimeDenied("monitor_output_cap")
                fingerprint = _digest(output)
                if fingerprint != data.get("last_output_digest"):
                    if data["model_admissions"] >= data["max_model_admissions"]:
                        data.update(state="EXPIRED", owner=None, reason="model_cap")
                        reason = "model_cap"
                    else:
                        data["model_admissions"] += 1
                if reason is None:
                    data.update(pending=pending, last_output_digest=fingerprint,
                                monitor_poll=data["polls"])
        if reason:
            raise RuntimeDenied(reason)
        return output


def _digest(text):
    import hashlib
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def _strict_json(text):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate_json_key")
            result[key] = value
        return result
    return json.loads(text, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite_json")))


def verify_ack(batch, receipt):
    """Return a minimal proof for an exact persisted final response, else None.

    Native bindings: gateway/session_cron.py (cron_result), session_admissions
    terminal/completed under cron-owner, state_meta admission result v1. Ack is
    one JSON object, no fences/commentary/extra keys/duplicate keys. Hash is
    computed FROM persisted final_response, never supplied by the model.
    """
    try:
        execution, admission, saved = receipt["execution"], receipt["admission"], receipt["saved"]
        eid, jid = batch["execution_id"], batch["job_id"]
        if not isinstance(eid, str) or not eid or ":" in eid:
            return None
        if (execution["id"] != eid or execution["job_id"] != jid
                or execution["status"] != "completed" or execution["error"] is not None
                or not execution["claimed_at"] or not execution["finished_at"]
                or admission["request_id"] != f"cron:{jid}:{eid}"
                or admission["principal_id"] != "cron-owner"
                or admission["status"] != "terminal" or admission["outcome"] != "completed"
                or not admission["admission_id"] or not admission["target_session_id"]):
            return None
        from datetime import datetime
        finished = datetime.fromisoformat(execution["finished_at"])
        if finished.tzinfo is None or finished.timestamp() < batch["created_at"]:
            return None
        value = saved["result"]
        response, cron = value["final_response"], value["cron_result"]
        if (value["completed"] is not True or value["failed"] is not False
                or value.get("error") or value.get("interrupted")
                or not isinstance(response, str) or len(response.encode("utf-8")) > 6500
                or not isinstance(cron, list) or len(cron) != 4
                or cron[0] is not True or not isinstance(cron[1], str)
                or cron[2] != response or cron[3] is not None):
            return None
        ack = _strict_json(response)
        expected = {k: batch[k] for k in ("nonce", "digest", "event_ids", "generation", "job_id", "execution_id")}
        expected["type"] = "deal_desk_ack"
        if (not isinstance(ack, dict) or type(ack.get("generation")) is not int
                or ack != expected):
            return None
        return dict(expected, admission_id=admission["admission_id"],
                    session_id=admission["target_session_id"], response_sha256=_digest(response))
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError, AttributeError):
        return None


def read_cron_receipt(profile_home, job_id, execution_id):
    """Bounded exact reads only; never initialize/migrate the native databases.

    Pin to an explicitly selected owning profile directory. No config, secrets,
    unrelated messages, session histories or broad scans are read. Missing,
    ambiguous, incompatible, locked or oversized records return None.
    """
    if (not isinstance(job_id, str) or not job_id or ":" in job_id
            or not isinstance(execution_id, str) or not execution_id or ":" in execution_id):
        return None
    def open_ro(path):
        conn = sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True, timeout=2)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
        return conn
    try:
        home = Path(profile_home)
        with closing(open_ro(home / "cron" / "executions.db")) as conn:
            rows = conn.execute(
                "SELECT id,job_id,status,claimed_at,finished_at,"
                "CASE WHEN error IS NULL THEN NULL ELSE 'execution_error' END AS error "
                "FROM executions WHERE id=? AND job_id=? LIMIT 2", (execution_id, job_id)).fetchall()
            if len(rows) != 1:
                return None
            execution = dict(rows[0])
        with closing(open_ro(home / "state.db")) as conn:
            conn.execute("BEGIN")
            rows = conn.execute(
                "SELECT admission_id,request_id,principal_id,target_session_id,status,outcome "
                "FROM session_admissions WHERE request_id=? AND principal_id='cron-owner' LIMIT 2",
                (f"cron:{job_id}:{execution_id}",)).fetchall()
            if len(rows) != 1:
                return None
            admission = dict(rows[0])
            rows = conn.execute(
                "SELECT value FROM state_meta WHERE key=? AND length(CAST(value AS BLOB))<=65536 LIMIT 2",
                ("gateway.admission.result.v1." + admission["admission_id"],)).fetchall()
            if len(rows) != 1:
                return None
            saved = _strict_json(rows[0]["value"])
        return {"execution": execution, "admission": admission, "saved": saved}
    except (OSError, sqlite3.Error, KeyError, ValueError, TypeError, RecursionError):
        return None
