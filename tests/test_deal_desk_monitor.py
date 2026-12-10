from __future__ import annotations

import unittest

from tools.deal_desk.monitor import stable_monitor_payload


class MonitorPayloadTests(unittest.TestCase):
    def test_empty_collection_has_stable_nonempty_baseline(self):
        result = {
            "status": "no_change",
            "pending_events": [],
            "errors": [],
            "events": [],
        }
        self.assertEqual(
            stable_monitor_payload(result),
            '{"errors":[],"events":[],"status":"no_change"}',
        )

    def test_pending_event_payload_omits_observation_time(self):
        event = {
            "event_id": "gmail:a:1",
            "channel": "gmail",
            "external_event_id": "1",
            "thread_id": "t1",
            "actor_id": "buyer@example.org",
            "body": "hello",
            "source_url": "https://example.test/1",
            "kind": "reply_candidate",
            "correlation_status": "matched",
            "evidence": {"read_only": True},
            "observed_at": "changes-every-run",
            "created_at": "stable",
            "status": "pending",
        }
        result = {"status": "no_change", "pending_events": [event], "errors": [], "events": []}
        first = stable_monitor_payload(result)
        event["observed_at"] = "different"
        second = stable_monitor_payload(result)
        self.assertEqual(first, second)
        self.assertIn('"status":"pending"', first)
        self.assertIn('"event_id":"gmail:a:1"', first)


if __name__ == "__main__":
    unittest.main()
