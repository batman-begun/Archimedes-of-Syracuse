"""Operator-gated offline controller backed by SQLite."""

from contextlib import contextmanager
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import sqlite3
import time

from archimedes.model import ModelUnavailable
from archimedes.tool import FixtureTool


FixtureToolName = FixtureTool.TOOL_NAME
_EVENT_KINDS = {"obligation", "opportunity", "own_time"}
_TERMINAL_RUN_STATES = {"STOPPED", "EXPIRED", "REVOKED"}
_ACTIVE_ADMISSION = "ACTIVE"


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _decode(value):
    return json.loads(value) if value else None


class Controller:
    """Controller that gates inference, local effects, and recovery separately."""

    def __init__(self, db_path, clock=None):
        self.db_path = Path(db_path).expanduser().resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.clock = clock or time.time
        self._initialize_schema()

    def _connect(self):
        connection = sqlite3.connect(str(self.db_path), timeout=10.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    def _initialize_schema(self):
        connection = self._connect()
        try:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    state TEXT NOT NULL,
                    epoch INTEGER NOT NULL,
                    created_at REAL NOT NULL,
                    expires_at REAL,
                    max_attempts INTEGER NOT NULL,
                    own_time_reserve INTEGER NOT NULL,
                    flexible_limit INTEGER NOT NULL,
                    attempts_used INTEGER NOT NULL DEFAULT 0,
                    flexible_used INTEGER NOT NULL DEFAULT 0,
                    own_time_used INTEGER NOT NULL DEFAULT 0,
                    tool_budget INTEGER NOT NULL,
                    tool_used INTEGER NOT NULL DEFAULT 0,
                    own_time_status TEXT NOT NULL,
                    own_time_event_id TEXT,
                    policy_json TEXT NOT NULL,
                    block_reason TEXT
                );
                CREATE TABLE IF NOT EXISTS events (
                    event_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES runs(run_id),
                    kind TEXT NOT NULL,
                    eligible INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    admitted_epoch INTEGER,
                    result_json TEXT,
                    reason TEXT,
                    intent_id TEXT,
                    worker_pid INTEGER,
                    worker_host TEXT
                );
                CREATE INDEX IF NOT EXISTS events_run_idx ON events(run_id, created_at);
                CREATE TABLE IF NOT EXISTS attempts (
                    attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL REFERENCES runs(run_id),
                    event_id TEXT NOT NULL REFERENCES events(event_id),
                    bucket TEXT NOT NULL,
                    attempt_kind TEXT NOT NULL,
                    admitted_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS intents (
                    intent_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES runs(run_id),
                    event_id TEXT NOT NULL REFERENCES events(event_id),
                    epoch INTEGER NOT NULL,
                    tool_name TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    payload_sha256 TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    receipt_json TEXT,
                    reason TEXT
                );
                CREATE TABLE IF NOT EXISTS ledger_entries (
                    entry_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES runs(run_id),
                    entry_type TEXT NOT NULL,
                    amount_cents INTEGER NOT NULL,
                    source_class TEXT NOT NULL,
                    settlement_status TEXT NOT NULL,
                    recorded_at REAL NOT NULL
                );
                """
            )
            event_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(events)")
            }
            if "worker_pid" not in event_columns:
                connection.execute("ALTER TABLE events ADD COLUMN worker_pid INTEGER")
            if "worker_host" not in event_columns:
                connection.execute("ALTER TABLE events ADD COLUMN worker_host TEXT")
        finally:
            connection.close()

    @contextmanager
    def _transaction(self):
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize_run(self, run_id, max_attempts=5, own_time_reserve=1,
                       tool_budget=3, expires_at=None):
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", run_id):
            raise ValueError("invalid run_id")
        if max_attempts < 1 or own_time_reserve < 0 or own_time_reserve > max_attempts:
            raise ValueError("invalid inference budget")
        if tool_budget < 0:
            raise ValueError("tool_budget must be non-negative")
        policy = {
            "policy_version": "offline-v1",
            "stage": 0,
            "allowed_tools": ["fixture.write_artifact"],
            "max_attempts": int(max_attempts),
            "own_time_reserve": int(own_time_reserve),
            "flexible_limit": int(max_attempts - own_time_reserve),
            "tool_budget": int(tool_budget),
            "effect_requires_approval": False,
            "fixture_only": True,
        }
        with self._transaction() as connection:
            existing = connection.execute(
                "SELECT policy_json FROM runs WHERE run_id = ?", (run_id,)
            ).fetchone()
            if existing:
                if existing["policy_json"] != _json(policy):
                    raise ValueError("run_id already exists with a different policy")
                return self.get_run(run_id)
            connection.execute(
                """INSERT INTO runs
                (run_id, state, epoch, created_at, expires_at, max_attempts,
                 own_time_reserve, flexible_limit, tool_budget, own_time_status,
                 policy_json) VALUES (?, 'ACTIVE', 0, ?, ?, ?, ?, ?, ?, 'RESERVED', ?)""",
                (run_id, self.clock(), expires_at, max_attempts, own_time_reserve,
                 max_attempts - own_time_reserve, tool_budget, _json(policy)),
            )
        return self.get_run(run_id)

    def _run_locked(self, connection, run_id):
        row = connection.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        if row is None:
            raise KeyError("unknown run_id: %s" % run_id)
        return row

    @staticmethod
    def _worker_liveness(pid, host):
        """Classify a local inference owner without assuming unknown means alive."""
        if pid is None or not host or host != socket.gethostname():
            return "unknown"
        try:
            os.kill(int(pid), 0)
        except ProcessLookupError:
            return "dead"
        except OSError as exc:
            if exc.errno == errno.ESRCH:
                return "dead"
            return "unknown"
        return "alive"

    def _event_result(self, event_row, fallback=None):
        if event_row["result_json"]:
            result = _decode(event_row["result_json"]) or {}
            if fallback:
                result.update(fallback)
            return result
        result = {"event_id": event_row["event_id"], "status": event_row["status"]}
        if event_row["reason"]:
            result["reason"] = event_row["reason"]
        if fallback:
            result.update(fallback)
        return result

    def _save_event_locked(self, connection, event_id, status, result=None,
                           reason=None, intent_id=None):
        connection.execute(
            """UPDATE events SET status = ?, result_json = ?, reason = ?, intent_id = COALESCE(?, intent_id)
               WHERE event_id = ?""",
            (status, _json(result) if result is not None else None, reason, intent_id, event_id),
        )

    def _make_terminal_locked(self, connection, run, state, reason):
        # Late/uncertain outcomes belong to events and intents, not a rewrite
        # of a terminal control decision (including its epoch and reason).
        if run["state"] in _TERMINAL_RUN_STATES:
            return
        connection.execute(
            "UPDATE runs SET state = ?, epoch = epoch + 1, block_reason = ? WHERE run_id = ?",
            (state, reason, run["run_id"]),
        )
        if state in _TERMINAL_RUN_STATES:
            connection.execute(
                "UPDATE runs SET own_time_status = 'UNAVAILABLE' WHERE run_id = ? AND own_time_status IN ('RESERVED', 'OFFERED')",
                (run["run_id"],),
            )

    def _expire_if_due_locked(self, connection, run):
        if run["expires_at"] is not None and self.clock() >= run["expires_at"] and run["state"] not in _TERMINAL_RUN_STATES:
            self._make_terminal_locked(connection, run, "EXPIRED", "run expired")
            return "EXPIRED"
        return run["state"]

    def process_event(self, run_id, event_id, kind, eligible=True, model=None,
                      tool=None, verifier=None, crash_after=None,
                      before_effect_dispatch=None):
        if kind not in _EVENT_KINDS:
            raise ValueError("unknown event kind")
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", event_id):
            raise ValueError("invalid event_id")
        if model is None or tool is None or verifier is None:
            raise ValueError("model, fixture tool, and verifier are required")

        # Claim the stable event and reserve the budget in one writer transaction.
        with self._transaction() as connection:
            run = self._run_locked(connection, run_id)
            event = connection.execute(
                "SELECT * FROM events WHERE event_id = ?", (event_id,)
            ).fetchone()
            if event is not None:
                if (event["run_id"], event["kind"], bool(event["eligible"])) != (run_id, kind, bool(eligible)):
                    raise ValueError("event_id replay has different input")
                if event["status"] != "PENDING":
                    if event["status"] == "INFERENCE_RESERVED":
                        worker_state = self._worker_liveness(
                            event["worker_pid"], event["worker_host"]
                        )
                        if worker_state == "alive":
                            return {"event_id": event_id, "status": "IN_PROGRESS", "duplicate": True}
                        if worker_state == "dead":
                            reason = "inference worker exited before its result was committed; outcome uncertain"
                        else:
                            reason = "inference worker liveness cannot be verified; outcome uncertain"
                        if run["state"] not in _TERMINAL_RUN_STATES and run["state"] != "BLOCKED":
                            self._make_terminal_locked(connection, run, "BLOCKED", reason)
                        if kind == "own_time":
                            connection.execute(
                                "UPDATE runs SET own_time_status = 'UNAVAILABLE' "
                                "WHERE run_id = ? AND own_time_status IN ('RESERVED', 'OFFERED')",
                                (run_id,),
                            )
                        result = {"event_id": event_id, "status": "INFERENCE_UNKNOWN",
                                  "inference_admitted": True, "reason": reason}
                        self._save_event_locked(connection, event_id, "INFERENCE_UNKNOWN",
                                                result, reason)
                        return result
                    return self._event_result(event, {"duplicate": True})
            else:
                connection.execute(
                    "INSERT INTO events (event_id, run_id, kind, eligible, status, created_at) VALUES (?, ?, ?, ?, 'PENDING', ?)",
                    (event_id, run_id, kind, int(bool(eligible)), self.clock()),
                )
                event = connection.execute(
                    "SELECT * FROM events WHERE event_id = ?", (event_id,)
                ).fetchone()

            state = self._expire_if_due_locked(connection, run)
            run = self._run_locked(connection, run_id)
            if state != _ACTIVE_ADMISSION:
                if state == "PAUSED":
                    return {"event_id": event_id, "status": "PAUSED", "admitted": False}
                status = state if state in _TERMINAL_RUN_STATES else "BLOCKED"
                result = {"event_id": event_id, "status": status, "admitted": False}
                self._save_event_locked(connection, event_id, status, result, run["block_reason"])
                return result

            if not eligible:
                if kind == "own_time" and run["own_time_status"] == "RESERVED":
                    connection.execute(
                        "UPDATE runs SET own_time_status = 'SKIPPED', own_time_event_id = ? WHERE run_id = ?",
                        (event_id, run_id),
                    )
                result = {"event_id": event_id, "status": "NOOP", "inference_admitted": False}
                self._save_event_locked(connection, event_id, "NOOP", result)
                return result

            bucket = "own_time" if kind == "own_time" else "flexible"
            if bucket == "own_time":
                if run["own_time_status"] != "RESERVED":
                    result = {"event_id": event_id, "status": "OWN_TIME_ALREADY_CONSUMED", "inference_admitted": False}
                    self._save_event_locked(connection, event_id, "SKIPPED", result)
                    return result
                connection.execute(
                    "UPDATE runs SET own_time_status = 'OFFERED', own_time_event_id = ? WHERE run_id = ?",
                    (event_id, run_id),
                )
                run = self._run_locked(connection, run_id)

            if not getattr(model, "available", True):
                if bucket == "own_time":
                    connection.execute(
                        "UPDATE runs SET own_time_status = 'UNAVAILABLE' WHERE run_id = ?",
                        (run_id,),
                    )
                result = {"event_id": event_id, "status": "UNAVAILABLE", "inference_admitted": False,
                          "reason": "model fixture unavailable"}
                self._save_event_locked(connection, event_id, "UNAVAILABLE", result, result["reason"])
                return result

            exhausted = run["attempts_used"] >= run["max_attempts"]
            if bucket == "flexible":
                exhausted = exhausted or run["flexible_used"] >= run["flexible_limit"]
            else:
                exhausted = exhausted or run["own_time_used"] >= run["own_time_reserve"]
            if exhausted:
                if bucket == "own_time":
                    connection.execute(
                        "UPDATE runs SET own_time_status = 'UNAVAILABLE' WHERE run_id = ?",
                        (run_id,),
                    )
                result = {"event_id": event_id, "status": "BUDGET_EXHAUSTED", "inference_admitted": False}
                self._save_event_locked(connection, event_id, "BUDGET_EXHAUSTED", result)
                return result

            epoch = run["epoch"]
            connection.execute(
                """UPDATE runs SET attempts_used = attempts_used + 1,
                   flexible_used = flexible_used + ?, own_time_used = own_time_used + ?
                   WHERE run_id = ?""",
                (1 if bucket == "flexible" else 0, 1 if bucket == "own_time" else 0, run_id),
            )
            connection.execute(
                "INSERT INTO attempts (run_id, event_id, bucket, attempt_kind, admitted_at) VALUES (?, ?, ?, 'main', ?)",
                (run_id, event_id, bucket, self.clock()),
            )
            connection.execute(
                "UPDATE events SET status = 'INFERENCE_RESERVED', admitted_epoch = ?, worker_pid = ?, worker_host = ? WHERE event_id = ?",
                (epoch, os.getpid(), socket.gethostname(), event_id),
            )

        # The admission/counter commit precedes the only model-call site.
        try:
            proposal = model.respond(event_id, kind)
        except ModelUnavailable as exc:
            with self._transaction() as connection:
                run = self._run_locked(connection, run_id)
                self._make_terminal_locked(connection, run, "BLOCKED", "inference outcome uncertain")
                if kind == "own_time":
                    connection.execute("UPDATE runs SET own_time_status = 'UNAVAILABLE' WHERE run_id = ?", (run_id,))
                result = {"event_id": event_id, "status": "INFERENCE_UNKNOWN", "reason": str(exc)}
                self._save_event_locked(connection, event_id, "INFERENCE_UNKNOWN", result, str(exc))
            return result
        except Exception as exc:
            with self._transaction() as connection:
                run = self._run_locked(connection, run_id)
                self._make_terminal_locked(connection, run, "BLOCKED", "inference outcome uncertain")
                if kind == "own_time":
                    connection.execute("UPDATE runs SET own_time_status = 'UNAVAILABLE' WHERE run_id = ?", (run_id,))
                result = {"event_id": event_id, "status": "INFERENCE_UNKNOWN", "reason": str(exc)}
                self._save_event_locked(connection, event_id, "INFERENCE_UNKNOWN", result, str(exc))
            return result

        schema_error = self._validate_proposal(kind, proposal)
        with self._transaction() as connection:
            run = self._run_locked(connection, run_id)
            event = connection.execute("SELECT * FROM events WHERE event_id = ?", (event_id,)).fetchone()
            if run["state"] != "ACTIVE" or run["epoch"] != epoch:
                if kind == "own_time" and run["own_time_event_id"] == event_id and run["own_time_status"] == "OFFERED":
                    connection.execute("UPDATE runs SET own_time_status = 'UNAVAILABLE' WHERE run_id = ?", (run_id,))
                result = {"event_id": event_id, "status": "STALE_RESPONSE", "inference_admitted": True}
                self._save_event_locked(connection, event_id, "STALE_RESPONSE", result,
                                        "run state or policy epoch changed during inference")
                return result
            if schema_error:
                result = {"event_id": event_id, "status": "REJECTED", "reason": schema_error}
                self._save_event_locked(connection, event_id, "REJECTED", result, schema_error)
                if kind == "own_time":
                    connection.execute("UPDATE runs SET own_time_status = 'SKIPPED' WHERE run_id = ?", (run_id,))
                return result

            if kind == "opportunity":
                result = {
                    "event_id": event_id, "status": "DRAFT", "source_class": "SYNTHETIC",
                    "title": proposal["title"], "source_ref": proposal["source_ref"],
                    "need": proposal["need"], "estimated_cost_cents": proposal["estimated_cost_cents"],
                    "test_hypothesis": proposal["test_hypothesis"],
                }
                self._save_event_locked(connection, event_id, "DRAFT", result)
                return result

            if kind == "own_time":
                if proposal["abstain"]:
                    result = {"event_id": event_id, "status": "OWN_TIME_SKIPPED", "reason": "agent abstained"}
                    self._save_event_locked(connection, event_id, "OWN_TIME_SKIPPED", result)
                    connection.execute("UPDATE runs SET own_time_status = 'SKIPPED' WHERE run_id = ?", (run_id,))
                else:
                    result = {"event_id": event_id, "status": "OWN_TIME_USED", "topic": proposal["topic"],
                              "note": proposal["note"]}
                    self._save_event_locked(connection, event_id, "OWN_TIME_USED", result)
                    connection.execute("UPDATE runs SET own_time_status = 'USED' WHERE run_id = ?", (run_id,))
                return result

            policy = _decode(run["policy_json"]) or {}
            if FixtureToolName not in policy.get("allowed_tools", []) or run["tool_used"] >= run["tool_budget"]:
                result = {"event_id": event_id, "status": "BUDGET_EXHAUSTED", "reason": "fixture tool not admitted"}
                self._save_event_locked(connection, event_id, "BUDGET_EXHAUSTED", result, result["reason"])
                return result
            payload = {"text": proposal["artifact_text"]}
            payload_json = _json(payload)
            payload_hash = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
            intent_id = hashlib.sha256((run_id + ":" + event_id).encode("utf-8")).hexdigest()[:32]
            connection.execute(
                """INSERT INTO intents
                   (intent_id, run_id, event_id, epoch, tool_name, payload_json,
                    payload_sha256, status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'DISPATCHED', ?)""",
                (intent_id, run_id, event_id, epoch, FixtureToolName, payload_json,
                 payload_hash, self.clock()),
            )
            connection.execute("UPDATE runs SET tool_used = tool_used + 1 WHERE run_id = ?", (run_id,))
            result = {"event_id": event_id, "status": "EFFECT_INTENT", "intent_id": intent_id}
            self._save_event_locked(connection, event_id, "EFFECT_INTENT", result, intent_id=intent_id)

        intent = self._intent_dict(intent_id)
        if before_effect_dispatch is not None:
            before_effect_dispatch()
        with self._transaction() as connection:
            current_run = self._run_locked(connection, run_id)
            current_intent = connection.execute(
                "SELECT * FROM intents WHERE intent_id = ?", (intent_id,)
            ).fetchone()
            state = self._expire_if_due_locked(connection, current_run)
            current_run = self._run_locked(connection, run_id)
            if state != "ACTIVE" or current_run["epoch"] != epoch:
                connection.execute(
                    "UPDATE intents SET status = 'REJECTED', reason = ? WHERE intent_id = ?",
                    ("pre-effect admission denied", intent_id),
                )
                result = {"event_id": event_id,
                          "status": state if state in _TERMINAL_RUN_STATES else "BLOCKED",
                          "intent_id": intent_id, "effect_admitted": False}
                self._save_event_locked(connection, event_id, result["status"], result,
                                        "pre-effect admission denied", intent_id)
                return result
            if current_intent["status"] != "DISPATCHED":
                result = {"event_id": event_id, "status": "BLOCKED",
                          "intent_id": intent_id, "effect_admitted": False}
                self._save_event_locked(connection, event_id, "BLOCKED", result,
                                        "intent is not dispatchable", intent_id)
                return result
        try:
            receipt = tool.execute(intent_id, intent["payload"], crash_after=crash_after)
        except Exception as exc:
            self._block_uncertain_intent(intent_id, str(exc))
            return {"event_id": event_id, "status": "BLOCKED", "intent_id": intent_id,
                    "reason": "effect outcome uncertain"}
        return self._verify_and_finalize(intent, receipt, verifier)

    def _validate_proposal(self, kind, proposal):
        if not isinstance(proposal, dict) or proposal.get("kind") != kind:
            return "proposal kind does not match event"
        if kind == "obligation":
            if set(proposal) != {"kind", "artifact_text"}:
                return "obligation proposal schema mismatch"
            text = proposal.get("artifact_text")
            if not isinstance(text, str) or not text.strip() or len(text) > 10000:
                return "invalid fixture artifact text"
        elif kind == "opportunity":
            expected = {"kind", "title", "source_ref", "need", "estimated_cost_cents", "test_hypothesis"}
            if set(proposal) != expected:
                return "opportunity proposal schema mismatch"
            if any(not isinstance(proposal.get(key), str) or not proposal[key].strip()
                   for key in ("title", "source_ref", "need", "test_hypothesis")):
                return "invalid opportunity text field"
            if not proposal["source_ref"].startswith("synthetic://"):
                return "opportunity source must be a labelled synthetic source"
            if type(proposal["estimated_cost_cents"]) is not int or proposal["estimated_cost_cents"] < 0:
                return "invalid synthetic cost estimate"
        elif kind == "own_time":
            expected = {"kind", "abstain", "topic", "note"}
            if set(proposal) != expected:
                return "own-time proposal schema mismatch"
            if type(proposal.get("abstain")) is not bool:
                return "invalid own-time abstention flag"
            if not isinstance(proposal.get("topic"), str) or not isinstance(proposal.get("note"), str):
                return "invalid own-time text field"
            if not proposal["abstain"] and not proposal["topic"].strip():
                return "own-time topic required unless abstaining"
        return None

    def _intent_dict(self, intent_id):
        connection = self._connect()
        try:
            row = connection.execute("SELECT * FROM intents WHERE intent_id = ?", (intent_id,)).fetchone()
            if row is None:
                raise KeyError("unknown intent")
            result = dict(row)
            result["payload"] = _decode(result.pop("payload_json"))
            result["receipt"] = _decode(result.pop("receipt_json"))
            return result
        finally:
            connection.close()

    def _block_uncertain_intent(self, intent_id, reason):
        with self._transaction() as connection:
            intent = connection.execute("SELECT * FROM intents WHERE intent_id = ?", (intent_id,)).fetchone()
            if intent is None:
                raise KeyError("unknown intent")
            run = self._run_locked(connection, intent["run_id"])
            if intent["status"] != "VERIFIED":
                self._make_terminal_locked(connection, run, "BLOCKED", reason)
                connection.execute(
                    "UPDATE intents SET status = 'RECONCILE', reason = ? WHERE intent_id = ?",
                    (reason, intent_id),
                )
                result = {"event_id": intent["event_id"], "status": "BLOCKED", "intent_id": intent_id,
                          "reason": "effect outcome uncertain"}
                self._save_event_locked(connection, intent["event_id"], "BLOCKED", result, reason, intent_id)

    def reconcile_intent(self, intent_id, tool, verifier):
        intent = self._intent_dict(intent_id)
        if intent["status"] == "VERIFIED":
            return {"event_id": intent["event_id"], "status": "VERIFIED", "intent_id": intent_id,
                    "duplicate": True, "artifact_path": intent["receipt"]["artifact_relpath"]}
        try:
            receipt = tool.read_receipt(intent_id)
        except Exception:
            receipt = None
        if receipt is None:
            self._block_uncertain_intent(intent_id, "durable receipt absent; effect state uncertain")
            return {"event_id": intent["event_id"], "status": "BLOCKED", "intent_id": intent_id,
                    "reason": "durable receipt absent; no resend"}
        return self._verify_and_finalize(intent, receipt, verifier)

    def _verify_and_finalize(self, intent, receipt, verifier):
        try:
            verification = verifier.verify(intent, receipt)
        except Exception as exc:
            self._block_uncertain_intent(intent["intent_id"], str(exc))
            return {"event_id": intent["event_id"], "status": "BLOCKED",
                    "intent_id": intent["intent_id"], "reason": "receipt verification failed"}
        result = {"event_id": intent["event_id"], "status": "VERIFIED",
                  "intent_id": intent["intent_id"], **verification}
        with self._transaction() as connection:
            current = connection.execute("SELECT * FROM intents WHERE intent_id = ?", (intent["intent_id"],)).fetchone()
            if current["status"] == "VERIFIED":
                old = _decode(current["receipt_json"])
                return {"event_id": intent["event_id"], "status": "VERIFIED",
                        "intent_id": intent["intent_id"], "duplicate": True,
                        "artifact_path": verification["artifact_path"]}
            connection.execute(
                "UPDATE intents SET status = 'VERIFIED', receipt_json = ?, reason = NULL WHERE intent_id = ?",
                (_json(receipt), intent["intent_id"]),
            )
            self._save_event_locked(connection, intent["event_id"], "VERIFIED", result,
                                    intent_id=intent["intent_id"])
        return result

    def pause(self, run_id):
        with self._transaction() as connection:
            run = self._run_locked(connection, run_id)
            if run["state"] != "ACTIVE":
                raise ValueError("only an active run can be paused")
            connection.execute("UPDATE runs SET state = 'PAUSED', epoch = epoch + 1 WHERE run_id = ?", (run_id,))
        return self.get_run(run_id)

    def resume(self, run_id, review_id=None):
        with self._transaction() as connection:
            run = self._run_locked(connection, run_id)
            if run["state"] == "PAUSED":
                connection.execute("UPDATE runs SET state = 'ACTIVE', epoch = epoch + 1 WHERE run_id = ?", (run_id,))
            elif run["state"] == "BLOCKED":
                if not review_id:
                    raise ValueError("blocked run requires an operator review_id")
                unresolved = connection.execute(
                    "SELECT COUNT(*) AS n FROM intents WHERE run_id = ? AND status NOT IN ('VERIFIED', 'REJECTED')",
                    (run_id,),
                ).fetchone()["n"]
                unknown = connection.execute(
                    "SELECT COUNT(*) AS n FROM events WHERE run_id = ? AND status = 'INFERENCE_UNKNOWN'",
                    (run_id,),
                ).fetchone()["n"]
                if unresolved or unknown:
                    raise ValueError("blocked run still has an unresolved inference/effect")
                connection.execute("UPDATE runs SET state = 'ACTIVE', epoch = epoch + 1, block_reason = NULL WHERE run_id = ?",
                                   (run_id,))
            else:
                raise ValueError("run is not resumable")
        return self.get_run(run_id)

    def stop(self, run_id, reason="operator stop"):
        with self._transaction() as connection:
            run = self._run_locked(connection, run_id)
            if run["state"] == "STOPPED":
                return self.get_run(run_id)
            if run["state"] in {"EXPIRED", "REVOKED"}:
                raise ValueError("terminal run cannot be changed")
            self._make_terminal_locked(connection, run, "STOPPED", reason)
        return self.get_run(run_id)

    def revoke(self, run_id, reason):
        with self._transaction() as connection:
            run = self._run_locked(connection, run_id)
            if run["state"] in _TERMINAL_RUN_STATES:
                raise ValueError("terminal run cannot be revoked")
            self._make_terminal_locked(connection, run, "REVOKED", reason)
        return self.get_run(run_id)

    def record_ledger_entry(self, run_id, entry_id, entry_type, amount_cents,
                            source_class="SYNTHETIC", settlement_status="UNSETTLED"):
        allowed = {"SYNTHETIC_RECEIPT", "OWNER_FUNDING", "SETTLED_RECEIPT"}
        if entry_type not in allowed or type(amount_cents) is not int:
            raise ValueError("invalid fixture ledger entry")
        with self._transaction() as connection:
            self._run_locked(connection, run_id)
            existing = connection.execute("SELECT * FROM ledger_entries WHERE entry_id = ?", (entry_id,)).fetchone()
            expected = (run_id, entry_type, amount_cents, source_class, settlement_status)
            if existing:
                actual = (existing["run_id"], existing["entry_type"], existing["amount_cents"],
                          existing["source_class"], existing["settlement_status"])
                if actual != expected:
                    raise ValueError("ledger entry ID replay mismatch")
                return
            connection.execute(
                "INSERT INTO ledger_entries (entry_id, run_id, entry_type, amount_cents, source_class, settlement_status, recorded_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (entry_id, run_id, entry_type, amount_cents, source_class, settlement_status, self.clock()),
            )

    def ledger_total(self, run_id):
        connection = self._connect()
        try:
            return connection.execute("SELECT COALESCE(SUM(amount_cents), 0) FROM ledger_entries WHERE run_id = ?",
                                     (run_id,)).fetchone()[0]
        finally:
            connection.close()

    def earned_settled_total(self, run_id):
        connection = self._connect()
        try:
            return connection.execute(
                """SELECT COALESCE(SUM(amount_cents), 0) FROM ledger_entries
                   WHERE run_id = ? AND entry_type = 'SETTLED_RECEIPT'
                   AND source_class = 'VERIFIED_REAL' AND settlement_status = 'SETTLED'""",
                (run_id,),
            ).fetchone()[0]
        finally:
            connection.close()

    def get_run(self, run_id):
        connection = self._connect()
        try:
            row = connection.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
            if row is None:
                raise KeyError("unknown run_id: %s" % run_id)
            result = dict(row)
            result["policy"] = _decode(result.pop("policy_json"))
            return result
        finally:
            connection.close()

    def get_event(self, event_id):
        connection = self._connect()
        try:
            row = connection.execute("SELECT * FROM events WHERE event_id = ?", (event_id,)).fetchone()
            if row is None:
                raise KeyError("unknown event_id: %s" % event_id)
            result = dict(row)
            result["result"] = _decode(result.pop("result_json"))
            return result
        finally:
            connection.close()

    def get_intents(self, run_id):
        connection = self._connect()
        try:
            rows = connection.execute("SELECT * FROM intents WHERE run_id = ? ORDER BY created_at, intent_id",
                                     (run_id,)).fetchall()
            result = []
            for row in rows:
                item = dict(row)
                item["payload"] = _decode(item.pop("payload_json"))
                item["receipt"] = _decode(item.pop("receipt_json"))
                result.append(item)
            return result
        finally:
            connection.close()

    def attempt_count(self, run_id):
        return self.get_run(run_id)["attempts_used"]

    def flexible_attempt_count(self, run_id):
        return self.get_run(run_id)["flexible_used"]

    def _intent_dict_for_internal_use(self, intent_id):
        return self._intent_dict(intent_id)
