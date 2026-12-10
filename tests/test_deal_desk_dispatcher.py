from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.deal_desk.dispatcher import DealDeskDispatcher
from tools.deal_desk.store import DealDeskStore


class DispatcherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = DealDeskStore(Path(self.temp.name) / "desk.sqlite3")
        self.store.initialize()
        self.store.upsert_opportunity({"id": "opp-1", "buyer": "Buyer", "stage": "contacted"})
        self.store.upsert_thread({
            "id": "gmail-1", "opportunity_id": "opp-1", "channel": "gmail",
            "account": "sender@example.test", "external_thread_id": "<orig@example>",
            "expected_actor": "buyer@example.org", "monitor_enabled": True,
        })
        self.store.upsert_thread({
            "id": "colony-1", "opportunity_id": "opp-1", "channel": "colony",
            "account": "example-agent", "external_thread_id": "post-1",
            "anchor_id": "anchor-1", "expected_actor": "buyer-1", "monitor_enabled": True,
        })

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    @staticmethod
    def _observation(thread_id, scope):
        return {
            "thread_id": thread_id, "checked_at": "2026-12-04T10:00:00+00:00",
            "scope": scope, "complete": True, "evidence": {"read_only": True}, "errors": [],
        }

    def test_collects_each_channel_applies_cursor_and_does_not_wake_on_unchanged_state(self):
        calls = []

        def gmail(threads, cursors):
            calls.append(("gmail", [t["id"] for t in threads], cursors))
            return {"events": [], "cursors": {"gmail-1": {"uid": 1}},
                    "observations": [self._observation("gmail-1", {"mailboxes": ["INBOX"]})], "errors": []}

        def colony(threads, cursors):
            calls.append(("colony", [t["id"] for t in threads], cursors))
            return {"events": [], "cursors": {"colony-1": {"seen": []}},
                    "observations": [self._observation("colony-1", {"post": "post-1"})], "errors": []}

        wake = []
        dispatcher = DealDeskDispatcher(self.store, {"gmail": gmail, "colony": colony})
        first = dispatcher.run(run_id="run-1", wake=lambda payload: wake.append(payload))
        second = dispatcher.run(run_id="run-2", wake=lambda payload: wake.append(payload))

        self.assertEqual(first["status"], "no_change")
        self.assertEqual(second["status"], "no_change")
        self.assertEqual(wake, [])
        self.assertEqual([item[0] for item in calls], ["colony", "gmail", "colony", "gmail"])
        self.assertEqual(self.store.get_cursor("gmail-1"), {"uid": 1})
        self.assertEqual(self.store.get_cursor("colony-1"), {"seen": []})

    def test_new_event_wakes_agent_but_acknowledges_only_after_verified_callback(self):
        event = {
            "event_id": "colony:example-agent:reply-1", "channel": "colony",
            "external_event_id": "reply-1", "thread_id": "colony-1", "actor_id": "buyer-1",
            "in_reply_to": "anchor-1", "body": "Can we discuss scope?", "source_url": "https://thecolony.cc/p/1",
            "kind": "reply_candidate", "correlation_status": "matched",
            "observed_at": "2026-12-04T10:01:00+00:00", "created_at": None,
            "evidence": {"read_only": True},
        }
        def empty(threads, cursors):
            return {"events": [], "cursors": {}, "errors": [],
                    "observations": [self._observation(t["id"], {}) for t in threads]}
        def colony(threads, cursors):
            return {"events": [event], "cursors": {"colony-1": {"seen": ["reply-1"]}},
                    "observations": [self._observation("colony-1", {"post": "post-1"})], "errors": []}

        payloads = []
        dispatcher = DealDeskDispatcher(self.store, {"gmail": empty, "colony": colony})
        result = dispatcher.run(run_id="run-1", wake=lambda payload: payloads.append(payload) or False)
        self.assertEqual(result["status"], "wake_unacknowledged")
        self.assertEqual(len(payloads), 1)
        self.assertEqual(self.store.pending_events()[0]["event_id"], event["event_id"])

        dispatcher.adapters["colony"] = empty
        acknowledged = dispatcher.run(
            run_id="run-2", wake=lambda payload: [event["event_id"]]
        )
        self.assertEqual(acknowledged["status"], "woke_and_acknowledged")
        self.assertEqual(self.store.pending_events(), [])

    def test_disabled_thread_never_reaches_adapter(self):
        self.store.upsert_thread({
            "id": "excluded", "opportunity_id": "opp-1", "channel": "gmail",
            "account": "sender@example.test", "external_thread_id": "<other@example.org>",
        })
        calls = []
        def record(threads, cursors):
            calls.extend(thread["id"] for thread in threads)
            return {"events": [], "cursors": {}, "observations": [], "errors": []}
        DealDeskDispatcher(self.store, {"gmail": record, "colony": record}).run()
        self.assertEqual(calls, ["colony-1", "gmail-1"])

    def test_source_error_is_not_healthy_no_change(self):
        def broken(threads, cursors):
            observations = [dict(self._observation(t["id"], {}), complete=False,
                                 errors=["imap_search_failed"]) for t in threads]
            return {"events": [], "cursors": {}, "observations": observations, "errors": ["imap_search_failed"]}
        dispatcher = DealDeskDispatcher(self.store, {"gmail": broken, "colony": lambda threads, cursors: {
            "events": [], "cursors": {}, "errors": [],
            "observations": [self._observation(t["id"], {}) for t in threads]
        }})
        result = dispatcher.run(run_id="run-1")
        self.assertEqual(result["status"], "source_error")
        self.assertEqual(result["errors"], ["imap_search_failed"])
        self.assertEqual(self.store.list_dispatch_runs()[0]["status"], "source_error")

    def test_stop_during_collection_prevents_cursor_commit(self):
        active = [True]
        def source(threads, cursors):
            active[0] = False
            return {"events": [], "cursors": {"colony-1": {"seen": ["reply"]}},
                    "observations": [self._observation("colony-1", {})], "errors": []}
        dispatcher = DealDeskDispatcher(self.store, {"colony": source})
        with self.assertRaisesRegex(RuntimeError, "control_inactive"):
            dispatcher.run(guard=lambda: active[0])
        self.assertIsNone(self.store.get_cursor("colony-1"))

    def test_adapter_cannot_commit_an_out_of_scope_thread(self):
        def source(threads, cursors):
            return {"events": [], "cursors": {"not-tracked": {"uid": 9}},
                    "observations": [self._observation("not-tracked", {})], "errors": []}
        result = DealDeskDispatcher(self.store, {"colony": source}).run()
        self.assertEqual(result["status"], "source_error")
        self.assertIn("adapter_scope_invalid:colony", result["errors"])
        observations = self.store.list_observations()
        self.assertEqual({"colony-1", "gmail-1"}, {o["thread_id"] for o in observations})
        self.assertTrue(all(o["complete"] is False for o in observations))
        self.assertIsNone(self.store.get_cursor("colony-1"))


if __name__ == "__main__":
    unittest.main()
