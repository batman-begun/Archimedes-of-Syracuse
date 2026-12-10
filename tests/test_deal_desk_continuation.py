from __future__ import annotations

import contextlib
import io
import hashlib
import json
import copy
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.deal_desk import cli
from tools.deal_desk.store import DealDeskStore


class ContinuationTests(unittest.TestCase):
    def setUp(self):
        scratch = cli.hermes_home() / "cache" / "scratch"
        scratch.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / "pipeline.sqlite3"
        store = DealDeskStore(self.db)
        store.initialize()
        store.close()
        self.source = self.root / "intent.json"
        self.source.write_text(json.dumps({"body": "Exact original priced offer", "message_id": "<offer@example.org>"}))
        self.packet = {
            "id": "r901:buyer", "buyer": "Buyer", "round": "R-901",
            "stage": "contacted", "source_url": "https://example.org/brief",
            "summary": "Bounded source-checking offer; no buyer agreement.",
            "offer": {"scope": "Check source claims", "price": {"currency": "USD", "amount": 300},
                      "deliverables": ["Traceability table"], "acceptance": "Buyer must agree rubric",
                      "exclusions": ["No publication"], "proposed_not_agreed": True},
            "contact": {"channels": [{"channel": "gmail", "account": "own@example.org",
                        "external_thread_id": "<offer@example.org>", "anchor_id": None,
                        "expected_actor": "buyer@example.org"}], "identity_limits": "Unverified legal buyer"},
            "history": [{"at": "2026-12-06T12:00:00Z", "event": "Sent once"}],
            "authority": {"grant_lineage": "example-grant-c", "status": "wait", "historical_grant": "One pitch",
                          "current_limits": "No automatic followup", "consumed_attempts": 1},
            "continuation": {"next_event": "Genuine reply", "next_action": "Inspect exact thread if admitted",
                             "blockers": ["Eligibility"], "buyer_questions": ["AI permitted?"],
                             "delivery_plan": ["Agree scope before production"], "input_data_gates": "Public only",
                             "completion_acceptance": "Agreed rubric then accepted delivery and settled fee"},
            "economics": {"settled": 0, "costs": None},
            "work_record": {"id": "acquisition", "version": 7, "status": "active"},
            "evidence": [str(self.source)],
            "evidence_sha256": {str(self.source): hashlib.sha256(self.source.read_bytes()).hexdigest()},
        }
        self.input = self.root / "input.json"

    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["--db", str(self.db), *args])
        return code, json.loads(out.getvalue())

    def install(self):
        self.input.write_text(json.dumps({"schema_version": 1, "dossiers": [self.packet]}))
        return self.run_cli("sync-dossiers", "--input", str(self.input), "--evidence-root", str(self.root))

    def test_resume_retains_full_evidence_without_original_source(self):
        code, installed = self.install()
        self.assertEqual(code, 0)
        self.assertEqual(installed["installed"], 1)
        self.source.unlink()
        code, resumed = self.run_cli("resume", self.packet["id"])
        self.assertEqual(code, 0)
        self.assertEqual(resumed["dossier"]["continuation"]["next_event"], "Genuine reply")
        self.assertEqual(json.loads(resumed["dossier"]["evidence"][0]["content"])["body"], "Exact original priced offer")
        self.assertFalse(resumed["threads"][0]["monitor_enabled"])
        code, summary = self.run_cli("resume", self.packet["id"], "--summary")
        self.assertEqual(code, 0)
        self.assertEqual(summary["dossier"]["continuation"], resumed["dossier"]["continuation"])
        self.assertNotIn("content", summary["dossier"]["evidence"][0])
        self.assertEqual(self.run_cli("check-dossiers")[1]["missing_dossiers"], [])

    def test_idempotent_sync_preserves_monitor_cursor_queue_and_revision(self):
        self.install()
        with contextlib.closing(sqlite3.connect(self.db)) as connection, connection:
            connection.execute("UPDATE threads SET monitor_enabled=1,cursor_json=?", ('{"uid":99}',))
        result = self.install()[1]
        self.assertEqual((result["installed"], result["unchanged"]), (0, 1))
        resumed = self.run_cli("resume", self.packet["id"])[1]
        self.assertEqual(resumed["revision"], 1)
        self.assertTrue(resumed["threads"][0]["monitor_enabled"])
        self.assertEqual(json.loads(resumed["threads"][0]["cursor_json"]), {"uid": 99})

    def test_missing_required_context_and_later_bad_evidence_reject_entire_batch(self):
        bad = copy.deepcopy(self.packet)
        bad["id"] = "r901:other"
        del bad["continuation"]["next_action"]
        self.input.write_text(json.dumps({"schema_version": 1, "dossiers": [self.packet, bad]}))
        with self.assertRaisesRegex(ValueError, "continuation.next_action"):
            self.run_cli("sync-dossiers", "--input", str(self.input), "--evidence-root", str(self.root))
        with contextlib.closing(sqlite3.connect(self.db)) as connection, connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM opportunities").fetchone()[0], 0)

    def test_evidence_escape_and_symlink_are_rejected(self):
        allowed = self.root / "allowed"
        allowed.mkdir()
        self.input.write_text(json.dumps({"schema_version": 1, "dossiers": [self.packet]}))
        with self.assertRaisesRegex(ValueError, "outside_allowed"):
            self.run_cli("sync-dossiers", "--input", str(self.input), "--evidence-root", str(allowed))
        link = allowed / "intent.json"
        link.symlink_to(self.source)
        self.packet["evidence"] = [str(link)]
        with self.assertRaisesRegex(ValueError, "outside_allowed"):
            self.install()

    def test_changed_evidence_creates_revision_and_retains_old_bytes(self):
        self.install()
        self.source.write_text('{"body":"Corrected fact, not resend"}')
        self.packet["evidence_sha256"][str(self.source)] = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.assertEqual(self.install()[1]["installed"], 1)
        self.assertEqual(self.run_cli("resume", self.packet["id"])[1]["revision"], 2)
        with contextlib.closing(sqlite3.connect(self.db)) as connection, connection:
            old = json.loads(connection.execute("SELECT payload_json FROM deal_dossiers WHERE revision=1").fetchone()[0])
        self.assertIn("Exact original priced offer", old["evidence"][0]["content"])

    def test_corruption_is_reported_and_resume_refuses_it(self):
        self.install()
        with contextlib.closing(sqlite3.connect(self.db)) as connection, connection:
            connection.execute("UPDATE deal_dossiers SET payload_json='{}'")
        code, result = self.run_cli("check-dossiers")
        self.assertEqual(code, 2)
        self.assertEqual(len(result["errors"]), 1)
        with self.assertRaisesRegex(ValueError, "hash_mismatch"):
            self.run_cli("resume", self.packet["id"])

    def test_conflicting_thread_rolls_back_opportunity_and_revision(self):
        self.install()
        self.packet["buyer"] = "Wrong buyer name"
        self.packet["contact"]["channels"][0]["external_thread_id"] = "<foreign@example.org>"
        with self.assertRaisesRegex(ValueError, "thread_conflict"):
            self.install()
        with contextlib.closing(sqlite3.connect(self.db)) as connection, connection:
            self.assertEqual(connection.execute("SELECT buyer FROM opportunities").fetchone()[0], "Buyer")
            self.assertEqual(connection.execute("SELECT count(*) FROM deal_dossiers").fetchone()[0], 1)

    def test_reads_do_not_change_database_bytes_and_missing_dossier_is_visible(self):
        with contextlib.closing(sqlite3.connect(self.db)) as connection, connection:
            connection.execute("INSERT INTO opportunities (id,buyer,created_at,updated_at) VALUES ('missing','B','then','then')")
        self.install()
        before = self.db.read_bytes()
        code, result = self.run_cli("check-dossiers")
        self.assertEqual((code, result["missing_dossiers"]), (2, ["missing"]))
        self.run_cli("resume", self.packet["id"])
        self.assertEqual(self.db.read_bytes(), before)

    def test_ledger_discovery_includes_later_rounds_without_fixed_round_ceiling(self):
        commercial = self.root / "goals" / "GOAL_1" / "commercial"
        folder = commercial / "2026-12-07-legacy-15"
        folder.mkdir(parents=True)
        ledger = folder / "pipeline-ledger.json"
        ledger.write_text('{"round":"LEGACY-15","opportunities":[]}')
        with patch.dict("os.environ", {"HERMES_HOME": str(self.root)}):
            self.assertIn(ledger, cli.historical_ledgers())

    def rewrite_payload(self, mutation, revision=1):
        with contextlib.closing(sqlite3.connect(self.db)) as connection, connection:
            raw = connection.execute("SELECT payload_json FROM deal_dossiers WHERE revision=?", (revision,)).fetchone()[0]
            packet = json.loads(raw)
            mutation(packet)
            raw = json.dumps(packet)
            connection.execute("UPDATE deal_dossiers SET payload_json=?,payload_sha256=? WHERE revision=?",
                               (raw, hashlib.sha256(raw.encode()).hexdigest(), revision))

    def test_resume_rejects_valid_hashed_payload_bound_to_wrong_id(self):
        self.install()
        self.rewrite_payload(lambda p: p.update(id="r901:wrong"))
        with self.assertRaisesRegex(ValueError, "identity_mismatch"):
            self.run_cli("resume", self.packet["id"])

    def test_registry_recipient_drift_rejected_on_resume_check_and_identical_sync(self):
        self.install()
        with contextlib.closing(sqlite3.connect(self.db)) as connection, connection:
            connection.execute("UPDATE threads SET expected_actor='wrong@example.org'")
        self.assertFalse(self.run_cli("check-dossiers")[1]["ok"])
        with self.assertRaisesRegex(ValueError, "thread_conflict"):
            self.run_cli("resume", self.packet["id"])
        with self.assertRaisesRegex(ValueError, "thread_conflict"):
            self.install()

    def test_identical_sync_rejects_corrupted_payload_not_just_digest_column(self):
        self.install()
        with contextlib.closing(sqlite3.connect(self.db)) as connection, connection:
            connection.execute("UPDATE deal_dossiers SET payload_json='{}'")
        with self.assertRaisesRegex(ValueError, "payload_hash_mismatch"):
            self.install()

    def test_changed_reviewed_evidence_requires_explicit_new_pin(self):
        self.source.write_text('Changed after review')
        with self.assertRaisesRegex(ValueError, "evidence_review_hash_mismatch"):
            self.install()
        with contextlib.closing(sqlite3.connect(self.db)) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM opportunities").fetchone()[0], 0)

    def test_check_audits_history_and_reports_malformed_content_per_row(self):
        self.install()
        self.packet["summary"] = "New reviewed summary"
        self.install()
        self.rewrite_payload(lambda p: p["evidence"][0].update(content=True))
        code, checked = self.run_cli("check-dossiers")
        self.assertEqual(code, 2)
        self.assertEqual(checked["errors"][0]["revision"], 1)

    def test_first_install_conflict_rolls_back_schema_too(self):
        self.install()
        with contextlib.closing(sqlite3.connect(self.db)) as connection, connection:
            connection.execute("DROP TABLE deal_dossiers")
        good = copy.deepcopy(self.packet)
        good["id"] = "r901:other"
        bad = copy.deepcopy(self.packet)
        bad["contact"]["channels"][0]["expected_actor"] = "wrong@example.org"
        self.input.write_text(json.dumps({"schema_version": 1, "dossiers": [good, bad]}))
        with self.assertRaisesRegex(ValueError, "thread_conflict"):
            self.run_cli("sync-dossiers", "--input", str(self.input), "--evidence-root", str(self.root))
        with contextlib.closing(sqlite3.connect(self.db)) as connection:
            self.assertFalse(connection.execute("SELECT 1 FROM sqlite_master WHERE name='deal_dossiers'").fetchall())
            self.assertEqual(connection.execute("SELECT count(*) FROM opportunities").fetchone()[0], 1)

    def test_empty_database_is_not_readiness_and_invalid_context_is_rejected(self):
        self.assertFalse(self.run_cli("check-dossiers")[1]["ok"])
        for section, key, invalid in [("continuation", "next_action", []), ("offer", "price", {}),
                                      ("contact", "channels", []), (None, "history", [{}])]:
            original = copy.deepcopy(self.packet)
            if section:
                self.packet[section][key] = invalid
            else:
                self.packet[key] = invalid
            with self.assertRaises(ValueError):
                self.install()
            self.packet = original


if __name__ == "__main__":
    unittest.main()
