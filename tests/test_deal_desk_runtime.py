from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.deal_desk import runtime


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=os.environ["TMPDIR"])
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "control.sqlite3"
        self.now = 1000.0
        self.control = runtime.RuntimeControl(self.path, clock=lambda: self.now)

    def initialize(self, **kw):
        values = dict(job_id="job-1", expires_at=1100, max_polls=4,
                      max_model_admissions=3, max_batch_attempts=2)
        values.update(kw)
        self.control.initialize(**values)

    def active(self, **kw):
        self.initialize(**kw)
        self.control.transition("ACTIVE")
        return self.control.claim("collector", lease_seconds=60)

    def test_missing_control_fails_closed_without_creation(self):
        with self.assertRaises(runtime.RuntimeDenied):
            self.control.snapshot()
        self.assertFalse(self.path.exists())

    def test_control_is_paused_first_and_terminal_states_cannot_rearm(self):
        self.initialize()
        self.assertEqual(self.control.snapshot()["state"], "PAUSED")
        with self.assertRaises(runtime.RuntimeDenied):
            self.control.claim("collector", lease_seconds=60)
        self.control.transition("ACTIVE")
        self.control.transition("STOPPED")
        with self.assertRaises(runtime.RuntimeDenied):
            self.control.transition("ACTIVE")
        with self.assertRaises(runtime.RuntimeDenied):
            self.initialize()
        self.assertEqual(runtime.RuntimeControl(self.path).snapshot()["state"], "STOPPED")

    def test_owner_lease_fences_stale_owners_and_poll_cap_expires(self):
        token = self.active(max_polls=1)
        with self.assertRaises(runtime.RuntimeDenied):
            self.control.claim("second", lease_seconds=60)
        self.assertEqual(self.control.admit_poll(token), 1)
        with self.assertRaises(runtime.RuntimeDenied):
            self.control.admit_poll(token)
        self.assertEqual(self.control.snapshot()["state"], "EXPIRED")
        with self.assertRaises(runtime.RuntimeDenied):
            self.control.transition("ACTIVE")

    def test_expiry_and_pause_revoke_owner(self):
        token = self.active()
        self.control.transition("PAUSED")
        self.control.transition("ACTIVE")
        with self.assertRaises(runtime.RuntimeDenied):
            self.control.guard(token)
        token = self.control.claim("new", lease_seconds=10)
        self.now += 11
        with self.assertRaises(runtime.RuntimeDenied):
            self.control.guard(token)
        other = self.control.claim("other", lease_seconds=60)
        self.now = 1100
        with self.assertRaises(runtime.RuntimeDenied):
            self.control.guard(other)
        self.assertEqual(self.control.snapshot()["state"], "EXPIRED")


    @staticmethod
    def event(event_id="reply-1", body="Scope question"):
        return {"event_id": event_id, "body": body, "channel": "colony",
                "thread_id": "thread-1", "kind": "reply_candidate"}

    def monitor(self, token, events=(), **kw):
        self.control.admit_poll(token)
        return self.control.monitor(token, events, **kw)

    def test_healthy_empty_output_is_stable_and_bootstrap_counts_once(self):
        token = self.active()
        first = self.monitor(token)
        self.now += 1
        second = self.monitor(token)
        self.assertEqual(first, second)
        self.assertEqual(json.loads(first)["status"], "healthy_empty")
        self.assertEqual(self.control.snapshot()["model_admissions"], 1)
        self.assertIsNone(self.control.snapshot()["pending"])

    def test_pending_batch_survives_restart_with_bounded_retry_generation(self):
        token = self.active(max_polls=5, max_model_admissions=5)
        first = json.loads(self.monitor(token, [self.event()]))
        reopened = runtime.RuntimeControl(self.path, clock=lambda: self.now)
        self.assertEqual(reopened.snapshot()["pending"]["nonce"], first["batch"]["nonce"])
        second = json.loads(self.monitor(token, [self.event(), self.event("later")]))
        self.assertEqual(first["batch"]["nonce"], second["batch"]["nonce"])
        self.assertEqual(first["batch"]["digest"], second["batch"]["digest"])
        self.assertEqual(second["batch"]["event_ids"], ["reply-1"])
        self.assertEqual(second["batch"]["generation"], 2)
        with self.assertRaises(runtime.RuntimeDenied):
            self.monitor(token, [self.event()])
        self.assertEqual(self.control.snapshot()["state"], "PAUSED")
        self.assertEqual(self.control.snapshot()["pending"]["generation"], 2)

    def test_model_cap_rejects_changed_output_and_never_clears_pending(self):
        token = self.active(max_model_admissions=1)
        self.monitor(token, [self.event()])
        with self.assertRaises(runtime.RuntimeDenied):
            self.monitor(token, [self.event()])
        self.assertEqual(self.control.snapshot()["state"], "EXPIRED")
        self.assertIsNotNone(self.control.snapshot()["pending"])

    def test_oversize_or_duplicate_or_changed_pending_event_fails_closed(self):
        token = self.active()
        for events in ([self.event(body="x" * 8000)], [self.event(), self.event()]):
            with self.assertRaises(runtime.RuntimeDenied):
                self.monitor(token, events)
        self.assertEqual(self.control.snapshot()["model_admissions"], 0)
        self.monitor(token, [self.event()])
        with self.assertRaises(runtime.RuntimeDenied):
            self.monitor(token, [self.event(body="edited")])
        self.assertIsNotNone(self.control.snapshot()["pending"])

    def test_source_errors_are_stable_visible_unknown_and_count_as_admission(self):
        token = self.active()
        first = self.monitor(token, errors=["source_incomplete"])
        second = self.monitor(token, errors=["source_incomplete"])
        self.assertEqual(first, second)
        self.assertEqual(json.loads(first)["status"], "source_unknown")
        self.assertEqual(self.control.snapshot()["model_admissions"], 1)


    def pipeline(self):
        conn = sqlite3.connect(Path(self.temp.name) / "pipeline.sqlite3")
        self.addCleanup(conn.close)
        conn.execute("CREATE TABLE effects (value TEXT)")
        conn.commit()
        return conn

    def test_guarded_commit_rolls_back_stop_during_write_without_rearming(self):
        token = self.active()
        conn = self.pipeline()
        def write(db):
            db.execute("INSERT INTO effects VALUES ('not committed')")
            self.control.transition("STOPPED")
        with self.assertRaises(runtime.RuntimeDenied):
            self.control.commit(token, conn, write)
        self.assertEqual(conn.execute("SELECT * FROM effects").fetchall(), [])
        self.assertEqual(self.control.snapshot()["state"], "STOPPED")

    def test_guarded_commit_succeeds_but_rolls_back_callback_failure(self):
        token = self.active()
        conn = self.pipeline()
        self.control.commit(token, conn, lambda db: db.execute("INSERT INTO effects VALUES ('committed')"))
        def broken(db):
            db.execute("INSERT INTO effects VALUES ('bad')")
            raise ValueError("fixture")
        with self.assertRaises(ValueError):
            self.control.commit(token, conn, broken)
        self.assertEqual(conn.execute("SELECT * FROM effects").fetchall(), [("committed",)])


    def ack_fixture(self, token):
        self.monitor(token, [self.event()], execution_id="exec-1")
        batch = self.control.snapshot()["pending"]
        ack = {k: batch[k] for k in ("nonce", "digest", "event_ids", "generation", "job_id", "execution_id")}
        ack["type"] = "deal_desk_ack"
        text = json.dumps(ack)
        receipt = {
            "execution": {"id": "exec-1", "job_id": "job-1", "status": "completed",
                          "claimed_at": "1970-01-01T00:16:39+00:00",
                          "finished_at": "1970-01-01T00:16:41+00:00", "error": None},
            "admission": {"admission_id": "adm-1", "request_id": "cron:job-1:exec-1",
                          "principal_id": "cron-owner", "status": "terminal", "outcome": "completed",
                          "target_session_id": "sess-1"},
            "saved": {"result": {"completed": True, "failed": False, "final_response": text,
                                  "cron_result": [True, "local document", text, None]}}}
        return batch, receipt

    def ack_pipeline(self):
        conn = self.pipeline()
        conn.execute("CREATE TABLE events (event_id TEXT PRIMARY KEY, status TEXT, acknowledged_run_id TEXT, acknowledged_at TEXT, body TEXT, channel TEXT, thread_id TEXT, kind TEXT)")
        conn.execute("INSERT INTO events VALUES ('reply-1', 'pending', NULL, NULL, 'Scope question', 'colony', 'thread-1', 'reply_candidate')")
        conn.commit()
        return conn

    def test_exact_persisted_ack_verifies_and_records_response_digest(self):
        import hashlib
        token = self.active()
        batch, receipt = self.ack_fixture(token)
        proof = runtime.verify_ack(batch, receipt)
        text = receipt["saved"]["result"]["final_response"]
        self.assertEqual(proof["response_sha256"], hashlib.sha256(text.encode()).hexdigest())
        conn = self.ack_pipeline()
        self.assertTrue(self.control.acknowledge(token, conn, readback=lambda job, execution: receipt))
        self.assertEqual(conn.execute("SELECT status,acknowledged_run_id FROM events").fetchone(),
                         ("acknowledged", "exec-1"))
        state = self.control.snapshot()
        self.assertIsNone(state["pending"])
        self.assertEqual(state["last_ack"]["response_sha256"], proof["response_sha256"])

    def test_unknown_stale_or_mismatched_receipts_leave_events_pending(self):
        import copy
        token = self.active()
        batch, good = self.ack_fixture(token)
        conn = self.ack_pipeline()
        edits = [
            ("execution", "status", "unknown"), ("execution", "job_id", "another"),
            ("admission", "status", "started"), ("admission", "outcome", "interrupted"),
            ("admission", "request_id", "cron:job-1:stale"),
            ("admission", "principal_id", "not-cron"),
        ]
        for section, field, value in edits:
            bad = copy.deepcopy(good)
            bad[section][field] = value
            self.assertIsNone(runtime.verify_ack(batch, bad))
            self.assertFalse(self.control.acknowledge(token, conn, readback=lambda *a: bad))
        for field, value in [("completed", False), ("failed", True), ("cron_result", [False,"","",None]),
                             ("final_response", "```json\n{}\n```"), ("final_response", "{}")]:
            bad = copy.deepcopy(good)
            bad["saved"]["result"][field] = value
            self.assertIsNone(runtime.verify_ack(batch, bad))
        bad = copy.deepcopy(good)
        doc = json.loads(bad["saved"]["result"]["final_response"])
        for field, value in [("nonce", "stale"), ("digest", "0"*64), ("event_ids", ["other"]),
                             ("generation", True), ("generation", 0), ("extra", "not exact")]:
            wrong = dict(doc, **{field: value})
            text = json.dumps(wrong)
            bad["saved"]["result"].update(final_response=text, cron_result=[True,"",text,None])
            self.assertIsNone(runtime.verify_ack(batch, bad))
        self.assertEqual(self.control.snapshot()["pending"], batch)
        self.assertEqual(conn.execute("SELECT status FROM events").fetchone()[0], "pending")

    def test_stop_during_ack_readback_or_pipeline_write_prevents_ack(self):
        token = self.active()
        _, receipt = self.ack_fixture(token)
        conn = self.ack_pipeline()
        conn.create_function("operator_stop", 0, lambda: self.control.transition("STOPPED") or 0)
        conn.execute("CREATE TRIGGER stop_before_ack BEFORE UPDATE ON events BEGIN SELECT operator_stop(); END")
        conn.commit()
        with self.assertRaises(runtime.RuntimeDenied):
            self.control.acknowledge(token, conn, readback=lambda *a: receipt)
        self.assertEqual(self.control.snapshot()["state"], "STOPPED")
        self.assertIsNotNone(self.control.snapshot()["pending"])
        self.assertEqual(conn.execute("SELECT status FROM events").fetchone()[0], "pending")

    def test_receipt_readback_is_exact_scoped_read_only_and_missing_fails_closed(self):
        token = self.active()
        batch, receipt = self.ack_fixture(token)
        home = Path(self.temp.name) / "profile"
        (home / "cron").mkdir(parents=True)
        cron = sqlite3.connect(home / "cron" / "executions.db")
        self.addCleanup(cron.close)
        cron.execute("CREATE TABLE executions (id,job_id,status,claimed_at,finished_at,error)")
        row = receipt["execution"]
        cron.execute("INSERT INTO executions VALUES (?,?,?,?,?,?)", tuple(row[k] for k in
                     ("id","job_id","status","claimed_at","finished_at","error")))
        cron.commit()
        state = sqlite3.connect(home / "state.db")
        self.addCleanup(state.close)
        state.execute("CREATE TABLE session_admissions (admission_id,request_id,principal_id,status,outcome,target_session_id)")
        row = receipt["admission"]
        state.execute("INSERT INTO session_admissions VALUES (?,?,?,?,?,?)", tuple(row[k] for k in
                      ("admission_id","request_id","principal_id","status","outcome","target_session_id")))
        state.execute("CREATE TABLE state_meta (key TEXT PRIMARY KEY, value TEXT)")
        state.execute("INSERT INTO state_meta VALUES (?,?)", ("gateway.admission.result.v1.adm-1",json.dumps(receipt["saved"])))
        state.commit()
        before = {p: p.read_bytes() for p in (home/"state.db",home/"cron"/"executions.db")}
        actual = runtime.read_cron_receipt(home, "job-1", "exec-1")
        self.assertIsNotNone(runtime.verify_ack(batch, actual))
        self.assertEqual(before, {p: p.read_bytes() for p in before})
        self.assertIsNone(runtime.read_cron_receipt(home, "job-1", "other"))
        absent = home/"absent"
        self.assertIsNone(runtime.read_cron_receipt(absent, "job-1", "exec-1"))
        self.assertFalse(absent.exists())


    def test_owner_token_is_required_and_release_does_not_release_other_owner(self):
        token = self.active()
        with self.assertRaises(runtime.RuntimeDenied):
            self.control.guard(None)
        self.control.release("wrong")
        self.control.guard(token)
        self.control.release(token)
        other = self.control.claim("other", lease_seconds=60)
        with self.assertRaises(runtime.RuntimeDenied):
            self.control.guard(token)
        self.control.guard(other)

    def test_corrupt_nonfinite_limits_fail_closed(self):
        self.initialize()
        with sqlite3.connect(self.path) as conn:
            data = json.loads(conn.execute("SELECT data FROM control").fetchone()[0])
            data.update(state="ACTIVE", max_model_admissions=float("nan"))
            conn.execute("UPDATE control SET data=?", (json.dumps(data),))
        conn.close()
        with self.assertRaises(runtime.RuntimeDenied):
            self.control.claim("collector", lease_seconds=60)

    def test_ack_refuses_when_persisted_event_body_changed_after_admission(self):
        # Use the actual store schema: proof must bind the persisted candidate,
        # not just its stable native ID.
        from tools.deal_desk.store import DealDeskStore
        token = self.active()
        store = DealDeskStore(Path(self.temp.name)/"real-schema.sqlite3")
        self.addCleanup(store.close)
        store.initialize()
        store.apply_collection({"events": [{**self.event(), "external_event_id": "native-1",
                                "correlation_status": "matched", "observed_at": "fixture"}],
                                "observations": [], "cursors": {}})
        self.monitor(token, store.pending_events(), execution_id="exec-1")
        batch = self.control.snapshot()["pending"]
        doc = {k: batch[k] for k in ("nonce","digest","event_ids","generation","job_id","execution_id")}
        doc["type"] = "deal_desk_ack"
        text = json.dumps(doc)
        receipt = {"execution": {"id":"exec-1","job_id":"job-1","status":"completed",
                   "error":None,"claimed_at":"1970-01-01T00:16:39+00:00","finished_at":"1970-01-01T00:16:41+00:00"},
                   "admission": {"admission_id":"a","request_id":"cron:job-1:exec-1","principal_id":"cron-owner",
                                 "status":"terminal","outcome":"completed","target_session_id":"s"},
                   "saved": {"result": {"completed":True,"failed":False,"final_response":text,
                                         "cron_result":[True,"",text,None]}}}
        store.connection.execute("UPDATE events SET body='tampered'")
        store.connection.commit()
        with self.assertRaises(runtime.RuntimeDenied):
            self.control.acknowledge(token, store.connection, readback=lambda *a: receipt)
        self.assertIsNotNone(self.control.snapshot()["pending"])
        self.assertEqual(store.pending_events()[0]["body"], "tampered")

    def test_stop_during_readback_preserves_pending(self):
        token = self.active()
        _, receipt = self.ack_fixture(token)
        conn = self.ack_pipeline()
        def readback(*a):
            self.control.transition("STOPPED")
            return receipt
        with self.assertRaises(runtime.RuntimeDenied):
            self.control.acknowledge(token, conn, readback=readback)
        self.assertIsNotNone(self.control.snapshot()["pending"])
        self.assertEqual(conn.execute("SELECT status FROM events").fetchone()[0], "pending")

    def test_duplicate_json_ack_and_stale_generation_are_rejected(self):
        token = self.active()
        batch, receipt = self.ack_fixture(token)
        original = receipt["saved"]["result"]["final_response"]
        duplicate = original[:-1] + ',"type":"deal_desk_ack"}'
        receipt["saved"]["result"].update(final_response=duplicate, cron_result=[True,"",duplicate,None])
        self.assertIsNone(runtime.verify_ack(batch, receipt))
        receipt["saved"]["result"].update(final_response=original, cron_result=[True,"",original,None])
        self.monitor(token, [self.event()], execution_id="exec-2")
        self.assertIsNone(runtime.verify_ack(self.control.snapshot()["pending"], receipt))


    def test_none_token_cannot_bypass_poll_or_monitor_admission(self):
        self.active()
        for action in (lambda: self.control.admit_poll(None), lambda: self.control.monitor(None)):
            with self.assertRaises(runtime.RuntimeDenied):
                action()
        self.assertEqual(self.control.snapshot()["polls"], 0)

    def test_corrupt_fractional_budget_fails_closed(self):
        self.initialize()
        conn = sqlite3.connect(self.path)
        self.addCleanup(conn.close)
        data = json.loads(conn.execute("SELECT data FROM control").fetchone()[0])
        data.update(state="ACTIVE", max_polls=1.5)
        conn.execute("UPDATE control SET data=?", (json.dumps(data),))
        conn.commit()
        with self.assertRaises(runtime.RuntimeDenied):
            self.control.snapshot()

    def test_denied_model_retry_preserves_last_emitted_batch_identifiers(self):
        token = self.active(max_model_admissions=1)
        self.monitor(token, [self.event()], execution_id="exec-1")
        batch = self.control.snapshot()["pending"]
        with self.assertRaises(runtime.RuntimeDenied):
            self.monitor(token, [self.event()], execution_id="exec-2")
        self.assertEqual(self.control.snapshot()["pending"], batch)


    def test_actual_store_ack_preserves_source_cursor_and_commercial_stage(self):
        from tools.deal_desk.store import DealDeskStore
        token = self.active()
        batch, receipt = self.ack_fixture(token)
        store = DealDeskStore(Path(self.temp.name)/"source-separation.sqlite3")
        self.addCleanup(store.close)
        store.initialize()
        store.upsert_opportunity({"id":"opp-1", "buyer":"Fixture", "stage":"contacted"})
        store.upsert_thread({"id":"thread-1", "opportunity_id":"opp-1", "channel":"colony",
                             "external_thread_id":"post-1", "cursor":{"seen":["native-1"]}})
        store.apply_collection({"events":[{**self.event(),"external_event_id":"native-1",
                                "correlation_status":"matched","observed_at":"fixture"}],
                                "observations":[],"cursors":{}})
        cursor = store.get_cursor("thread-1")
        self.assertTrue(self.control.acknowledge(token, store.connection, readback=lambda *a: receipt))
        self.assertEqual(store.pending_events(), [])
        self.assertEqual(store.get_cursor("thread-1"), cursor)
        self.assertEqual(store.get_opportunity("opp-1")["stage"], "contacted")

    def test_simultaneous_owners_have_one_durable_winner(self):
        from concurrent.futures import ThreadPoolExecutor
        import threading
        self.initialize()
        self.control.transition("ACTIVE")
        ready = threading.Barrier(2)
        def claim(name):
            ready.wait(timeout=2)
            try:
                return runtime.RuntimeControl(self.path, clock=lambda: self.now).claim(name, lease_seconds=60)
            except runtime.RuntimeDenied:
                return None
        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(claim, ["one", "two"]))
        self.assertEqual(sum(item is not None for item in results), 1)
        winner = next(item for item in results if item is not None)
        self.assertEqual(self.control.snapshot()["owner"]["token"], winner)


if __name__ == "__main__":
    unittest.main()
