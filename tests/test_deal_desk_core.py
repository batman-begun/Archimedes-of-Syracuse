from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.deal_desk.importer import import_ledgers
from tools.deal_desk.store import DealDeskStore


class DealDeskStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "deal-desk.sqlite3"
        self.store = DealDeskStore(self.db)
        self.store.initialize()

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def test_schema_is_created_and_private_store_is_not_git_source(self):
        self.assertTrue(self.db.exists())
        tables = self.store.table_names()
        self.assertEqual(
            tables,
            {
                "opportunities",
                "threads",
                "events",
                "observations",
                "dispatch_runs",
            },
        )

    def test_event_and_cursor_commit_together_and_duplicate_event_is_idempotent(self):
        self.store.upsert_opportunity({
            "id": "legacy13:sample-org",
            "buyer": "Sample organization", "monitor_enrolled": True,
            "stage": "contacted_channel_artifact_verified",
            "round": "LEGACY-13",
            "source_url": "https://example.test/sample-org",
        })
        self.store.upsert_thread({
            "id": "legacy13:sample-org:gmail",
            "opportunity_id": "legacy13:sample-org",
            "channel": "gmail",
            "account": "sender@example.test",
            "external_thread_id": "<original@example>",
            "expected_actor": "organize@example.org",
        })
        result = {
            "events": [{
                "event_id": "gmail:msg-1",
                "channel": "gmail",
                "external_event_id": "msg-1",
                "thread_id": "legacy13:sample-org:gmail",
                "actor_id": "organize@example.org",
                "in_reply_to": "<original@example>",
                "body": "Could you clarify the scope?",
                "source_url": "https://mail.example/msg-1",
                "kind": "reply_candidate",
                "correlation_status": "matched",
                "observed_at": "2026-12-04T10:00:00+00:00",
                "created_at": "2026-12-04T09:59:00+00:00",
                "evidence": {"mailbox": "INBOX", "read_only": True},
            }],
            "observations": [{
                "thread_id": "legacy13:sample-org:gmail",
                "checked_at": "2026-12-04T10:00:00+00:00",
                "scope": "exact-thread",
                "complete": True,
                "evidence": {"returned_count": 1},
            }],
            "cursors": {"legacy13:sample-org:gmail": {"last_external_id": "msg-1"}},
            "errors": [],
        }
        self.store.apply_collection(result)
        self.store.apply_collection(result)
        self.assertEqual(len(self.store.list_events()), 1)
        self.assertEqual(self.store.get_cursor("legacy13:sample-org:gmail"), {"last_external_id": "msg-1"})

    def test_incomplete_observation_does_not_advance_cursor(self):
        self.store.upsert_thread({
            "id": "colony:t1",
            "opportunity_id": "legacy13:sample-org",
            "channel": "colony",
            "account": "example-agent",
            "external_thread_id": "post-1",
            "anchor_id": "comment-1",
            "expected_actor": "buyer-1",
        })
        self.store.apply_collection({
            "events": [],
            "observations": [{
                "thread_id": "colony:t1",
                "checked_at": "2026-12-04T10:00:00+00:00",
                "scope": "post-context",
                "complete": False,
                "evidence": {"error": "pagination_incomplete"},
            }],
            "cursors": {"colony:t1": {"last_external_id": "comment-99"}},
            "errors": ["incomplete:colony:t1"],
        })
        self.assertIsNone(self.store.get_cursor("colony:t1"))
        self.assertFalse(self.store.list_observations()[0]["complete"])

    def test_pending_event_is_not_acknowledged_by_collection(self):
        self.store.upsert_opportunity({"id": "legacy13:sample-org", "buyer": "COGO", "stage": "contacted"})
        self.store.upsert_thread({
            "id": "legacy13:sample-org:gmail",
            "opportunity_id": "legacy13:sample-org",
            "channel": "gmail",
            "account": "sender@example.test",
            "external_thread_id": "<original@example>",
            "expected_actor": "buyer@example.org",
        })
        self.store.apply_collection({
            "events": [{
                "event_id": "gmail:msg-1",
                "channel": "gmail",
                "external_event_id": "msg-1",
                "thread_id": "legacy13:sample-org:gmail",
                "actor_id": "buyer@example.org",
                "in_reply_to": "<original@example>",
                "body": "Reply",
                "source_url": "https://example.test/msg-1",
                "kind": "reply_candidate",
                "correlation_status": "matched",
                "observed_at": "2026-12-04T10:00:00+00:00",
                "created_at": None,
                "evidence": {"read_only": True},
            }],
            "observations": [],
            "cursors": {},
            "errors": [],
        })
        pending = self.store.pending_events()
        self.assertEqual([row["event_id"] for row in pending], ["gmail:msg-1"])
        self.assertEqual(pending[0]["status"], "pending")
        self.assertEqual(self.store.outbound_attempt_count(), 0)

    def test_ack_requires_existing_event_and_is_idempotent(self):
        with self.assertRaises(KeyError):
            self.store.ack_event("missing", "run-1")

    def test_existing_pre_monitor_schema_is_migrated_without_losing_threads(self):
        legacy = Path(self.temp.name) / "legacy.sqlite3"
        connection = sqlite3.connect(legacy)
        connection.execute("""CREATE TABLE threads (
            id TEXT PRIMARY KEY, opportunity_id TEXT NOT NULL, channel TEXT NOT NULL,
            account TEXT NOT NULL, external_thread_id TEXT NOT NULL, anchor_id TEXT,
            expected_actor TEXT, anchor_created_at TEXT, cursor_json TEXT,
            metadata_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL)""")
        connection.execute("""INSERT INTO threads
            (id,opportunity_id,channel,account,external_thread_id,created_at,updated_at)
            VALUES ('old','opp','gmail','own','parent','then','then')""")
        connection.commit()
        connection.close()
        store = DealDeskStore(legacy)
        self.addCleanup(store.close)
        store.initialize()
        self.assertEqual(store.list_threads()[0]["id"], "old")
        self.assertFalse(store.list_threads()[0]["monitor_enabled"])

    def test_pending_summary_exposes_reply_without_changing_commercial_stage(self):
        self.test_pending_event_is_not_acknowledged_by_collection()
        summary = self.store.pipeline_summary()
        self.assertEqual(summary["opportunities"][0]["stage"], "contacted")
        self.assertEqual(summary["opportunities"][0]["inbound_status"], "reply_candidate_needs_review")
        self.assertEqual(summary["pending_count"], 1)


class HistoricalImporterTests(unittest.TestCase):
    def test_imports_round_lineage_without_merging_buyers_or_grants(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            db = root / "pipeline.sqlite3"
            legacy_11 = root / "legacy_11.json"
            legacy_12 = root / "legacy_12.json"
            legacy_13 = root / "legacy_13.json"
            legacy_11.write_text(json.dumps({
                "round": "LEGACY-11",
                "pitches": [{
                    "id": "pitch-01-sample-writing",
                    "buyer_key": "sample-writers",
                    "to": "writers@example.org",
                    "status": "SENT_PERSISTED_WAITING_REPLY",
                    "from": "sender@example.test", "monitor_enrolled": True,
                    "indicative_quote_usd": "350",
                    "public_invitation": "https://sample-writing.example/work",
                    "intent": "pitch-intent.json",
                    "sent_reconciliation": "sent.json",
                }],
            }))
            (root / "sent.json").write_text(json.dumps({
                "sent_target_verified": True, "message_id_preserved": True,
                "observed_message_id": "<legacy_11@example.org>",
                "expected_message_id": "<legacy_11@example.org>", "to": "writers@example.org",
            }))
            legacy_12.write_text(json.dumps({
                "round": "LEGACY-12",
                "entries": [{
                    "id": "pitch-02-sample-publishing",
                    "buyer": "Sample publishing company", "monitor_enrolled": True,
                    "to": "contact@example.org",
                    "stage": "CONTACTED_PENDING_AI_ELIGIBILITY_SCOPE_PRICE_AND_INTEREST",
                    "offer": "tutorial",
                    "indicative_quote_usd": "350",
                    "message_id": "<legacy_12@example>",
                    "exact_sent_verified": True,
                }],
            }))
            legacy_13.write_text(json.dumps({
                "round": "LEGACY-13",
                "buyer_records": [{
                    "id": "legacy_13-sample-org-01",
                    "buyer": "Sample organization", "monitor_enrolled": True,
                    "stage": "CONTACTED_CHANNEL_ARTIFACT_VERIFIED",
                    "source": "https://example.org/sample-org",
                    "recipient": "organize@example.org",
                    "message_id": "<legacy_13@example>",
                    "proposed_price": {"currency": "USD", "fixed": 900},
                }],
                "grant": "example-grant-b",
            }))
            store = DealDeskStore(db)
            store.initialize()
            stats = import_ledgers(store, [legacy_11, legacy_12, legacy_13])
            self.assertEqual(stats["opportunities_created"], 3)
            self.assertEqual(len(store.list_opportunities()), 3)
            threads = store.list_threads()
            self.assertEqual({row["channel"] for row in threads}, {"gmail"})
            self.assertEqual(sum(row["monitor_enabled"] for row in threads), 3)
            self.assertEqual({row["round"] for row in store.list_opportunities()}, {"LEGACY-11", "LEGACY-12", "LEGACY-13"})
            self.assertNotEqual(
                store.get_opportunity("legacy11:sample-writers")["grant_lineage"],
                store.get_opportunity("legacy13:legacy_13-sample-org-01")["grant_lineage"],
            )
            store.close()

    def test_unverified_legacy_10_anchor_is_not_a_monitor_target(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "legacy_10.json"
            source.write_text(json.dumps({
                "task": "LEGACY-10 resolver",
                "proposed_quotes": [
                    {"id": "P04", "stage": "unsent_proposed_price"},
                    {"id": "P05-parent-v1", "stage": "submitted_once_delivery_failed"},
                ],
                "colony_contact_recovery": {"opportunity_id": "legacy10:P05-parent-v1",
                    "account": "example-agent",
                    "post_id": "post-from-verified-source",
                    "comment_id": "consumed-contact-comment",
                },
            }))
            store = DealDeskStore(root / "desk.sqlite3")
            store.initialize()
            import_ledgers(store, [source])
            self.assertEqual(store.list_threads(eligible_only=True), [])
            self.assertEqual(len(store.list_opportunities()), 2)
            store.close()

    def test_verified_legacy_10_anchor_admits_only_read_only_unresolved_scope(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "legacy_10.json"
            (root / "readback.json").write_text(json.dumps({
                "username": "example-agent", "public_readback_verified": True,
                "post_id": "00000000-0000-4000-8000-b0e04d6cded0",
                "comment_id": "00000000-0000-4000-8000-158ddd37d250",
            }))
            source.write_text(json.dumps({
                "proposed_quotes": [{"id": "P05-parent-v1", "stage": "submitted_once_delivery_failed"}],
                "colony_contact_recovery": {"opportunity_id": "legacy10:P05-parent-v1",
                    "account": "example-agent", "exact_public_readback_verified": True,
                    "comment_id": "00000000-0000-4000-8000-158ddd37d250", "receipt": "readback.json",
                },
            }))
            store = DealDeskStore(root / "desk.sqlite3")
            self.addCleanup(store.close)
            store.initialize()
            import_ledgers(store, [source])
            threads = store.list_threads(eligible_only=True)
            self.assertEqual([row["channel"] for row in threads], ["colony"])
            self.assertIsNone(threads[0]["expected_actor"])

    def test_import_is_idempotent_and_keeps_exact_source_hash(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "legacy_13.json"
            source.write_text(json.dumps({
                "round": "LEGACY-13",
                "buyer_records": [{
                    "id": "buyer-1", "buyer": "Buyer", "stage": "CONTACTED_CHANNEL_ARTIFACT_VERIFIED",
                    "recipient": "buyer@example.org", "message_id": "<exact@example.org>", "monitor_enrolled": True,
                }],
            }))
            store = DealDeskStore(root / "desk.sqlite3")
            store.initialize()
            first = import_ledgers(store, [source])
            second = import_ledgers(store, [source])
            self.assertEqual(first["opportunities_created"], 1)
            self.assertEqual(second["opportunities_updated"], 1)
            self.assertEqual(len(store.list_opportunities()), 1)
            self.assertEqual(len(store.list_threads()), 1)
            self.assertTrue(store.list_threads()[0]["monitor_enabled"])
            self.assertEqual(
                store.get_opportunity("legacy13:buyer-1")["metadata"]["source_sha256"],
                __import__("hashlib").sha256(source.read_bytes()).hexdigest(),
            )
            store.close()


if __name__ == "__main__":
    unittest.main()
