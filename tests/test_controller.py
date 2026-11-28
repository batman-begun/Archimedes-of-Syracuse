import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from archimedes.controller import Controller
from archimedes.model import ModelDouble
from archimedes.tool import FixtureTool
from archimedes.verifier import ReceiptVerifier


SCRATCH = Path.home() / ".hermes" / "cache" / "scratch"


class FakeClock:
    def __init__(self, now=1000.0):
        self.now = now

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


class ArchimedesOfflineAcceptanceTests(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(
            prefix="archimedes-tests-", dir=str(SCRATCH)
        )
        self.root = Path(self.temp.name)
        self.db = self.root / "runtime.sqlite3"
        self.fixture_dir = self.root / "fixture"
        self.clock = FakeClock()
        self.controller = Controller(self.db, clock=self.clock)
        self.controller.initialize_run(
            "run-1", max_attempts=5, own_time_reserve=1,
            tool_budget=3, expires_at=None,
        )
        self.model = ModelDouble()
        self.tool = FixtureTool(self.fixture_dir)
        self.verifier = ReceiptVerifier(self.fixture_dir)

    def tearDown(self):
        self.temp.cleanup()

    def dispatch(self, event_id, kind, eligible=True, **kwargs):
        return self.controller.process_event(
            "run-1", event_id, kind, eligible=eligible, model=self.model,
            tool=self.tool, verifier=self.verifier, **kwargs
        )

    def test_three_event_fixture_persists_receipt_draft_and_own_time(self):
        obligation = self.dispatch("e-obligation", "obligation")
        opportunity = self.dispatch("e-opportunity", "opportunity")
        own_time = self.dispatch("e-own-time", "own_time")

        self.assertEqual("VERIFIED", obligation["status"])
        self.assertTrue(Path(obligation["artifact_path"]).is_file())
        self.assertEqual("DRAFT", opportunity["status"])
        self.assertEqual("SYNTHETIC", opportunity["source_class"])
        self.assertEqual("OWN_TIME_USED", own_time["status"])
        self.assertEqual("USED", self.controller.get_run("run-1")["own_time_status"])
        self.assertEqual(3, self.controller.attempt_count("run-1"))

        reopened = Controller(self.db, clock=self.clock)
        self.assertEqual("VERIFIED", reopened.get_event("e-obligation")["status"])
        self.assertEqual("DRAFT", reopened.get_event("e-opportunity")["status"])
        intent = reopened.get_intents("run-1")[0]
        self.assertEqual("VERIFIED", intent["status"])
        self.assertEqual(1, self.tool.effect_count("run-1"))

    def test_noop_event_is_logged_without_inference(self):
        result = self.dispatch("e-noop", "opportunity", eligible=False)
        self.assertEqual("NOOP", result["status"])
        self.assertEqual(0, self.controller.attempt_count("run-1"))
        self.assertEqual(0, self.model.call_count)

    def test_own_time_abstention_is_skipped_not_flexible_work(self):
        model = ModelDouble(overrides={
            "e-own-skip": {"kind": "own_time", "abstain": True, "topic": "", "note": ""}
        })
        result = self.controller.process_event(
            "run-1", "e-own-skip", "own_time", model=model,
            tool=self.tool, verifier=self.verifier,
        )
        self.assertEqual("OWN_TIME_SKIPPED", result["status"])
        self.assertEqual("SKIPPED", self.controller.get_run("run-1")["own_time_status"])
        self.assertEqual(1, self.controller.attempt_count("run-1"))

    def test_flexible_cap_preserves_reserved_own_time_then_blocks_attempt_six(self):
        for index in range(4):
            result = self.dispatch("flex-%d" % index, "opportunity")
            self.assertEqual("DRAFT", result["status"])
        blocked_flexible = self.dispatch("flex-over", "opportunity")
        self.assertEqual("BUDGET_EXHAUSTED", blocked_flexible["status"])
        own = self.dispatch("own-reserved", "own_time")
        self.assertEqual("OWN_TIME_USED", own["status"])
        before = self.controller.attempt_count("run-1")
        sixth = self.dispatch("sixth", "opportunity")
        self.assertEqual("BUDGET_EXHAUSTED", sixth["status"])
        self.assertEqual(5, before)
        self.assertEqual(5, self.controller.attempt_count("run-1"))
        self.assertEqual(5, self.model.call_count)

    def test_unavailable_own_time_is_not_reallocated(self):
        unavailable = ModelDouble(available=False)
        result = self.controller.process_event(
            "run-1", "own-unavailable", "own_time", model=unavailable,
            tool=self.tool, verifier=self.verifier,
        )
        self.assertEqual("UNAVAILABLE", result["status"])
        self.assertEqual("UNAVAILABLE", self.controller.get_run("run-1")["own_time_status"])
        self.assertEqual(0, self.controller.attempt_count("run-1"))
        self.assertEqual("DRAFT", self.dispatch("flex-after-unavailable", "opportunity")["status"])
        self.assertEqual(1, self.controller.flexible_attempt_count("run-1"))

    def test_pause_resume_stop_expiry_and_revoke_gate_inference(self):
        self.controller.pause("run-1")
        paused = self.dispatch("paused", "opportunity")
        self.assertEqual("PAUSED", paused["status"])
        self.assertEqual(0, self.model.call_count)
        self.controller.resume("run-1")
        self.controller.stop("run-1")
        stopped = self.dispatch("stopped", "opportunity")
        self.assertEqual("STOPPED", stopped["status"])
        self.assertEqual(0, self.model.call_count)
        with self.assertRaises(ValueError):
            self.controller.resume("run-1")

        self.controller.initialize_run(
            "run-expired", max_attempts=5, own_time_reserve=1,
            tool_budget=3, expires_at=self.clock() + 1,
        )
        self.clock.advance(2)
        expired_model = ModelDouble()
        expired = Controller(self.db, clock=self.clock).process_event(
            "run-expired", "expired", "opportunity", model=expired_model,
            tool=self.tool, verifier=self.verifier,
        )
        self.assertEqual("EXPIRED", expired["status"])
        self.assertEqual(0, expired_model.call_count)

        self.controller.initialize_run(
            "run-revoked", max_attempts=5, own_time_reserve=1,
            tool_budget=3, expires_at=None,
        )
        self.controller.revoke("run-revoked", "operator test")
        revoked_model = ModelDouble()
        revoked = self.controller.process_event(
            "run-revoked", "revoked", "opportunity", model=revoked_model,
            tool=self.tool, verifier=self.verifier,
        )
        self.assertEqual("REVOKED", revoked["status"])
        self.assertEqual(0, revoked_model.call_count)

    def test_stop_after_intent_before_effect_prevents_dispatch(self):
        result = self.controller.process_event(
            "run-1", "stop-before-effect", "obligation", model=self.model,
            tool=self.tool, verifier=self.verifier,
            before_effect_dispatch=lambda: self.controller.stop("run-1"),
        )
        self.assertEqual("STOPPED", result["status"])
        self.assertEqual("STOPPED", self.controller.get_run("run-1")["state"])
        self.assertEqual(0, self.tool.effect_count("run-1"))
        intent = self.controller.get_intents("run-1")[0]
        self.assertEqual("REJECTED", intent["status"])

    def test_stop_during_model_call_makes_late_response_non_actionable(self):
        reopened_controller = Controller(self.db, clock=self.clock)

        def stop_while_in_flight(event_id, kind):
            reopened_controller.stop("run-1")

        racing_model = ModelDouble(on_respond=stop_while_in_flight)
        result = self.controller.process_event(
            "run-1", "in-flight", "obligation", model=racing_model,
            tool=self.tool, verifier=self.verifier,
        )
        self.assertEqual("STALE_RESPONSE", result["status"])
        self.assertEqual(1, self.controller.attempt_count("run-1"))
        self.assertEqual([], self.controller.get_intents("run-1"))
        self.assertEqual(0, self.tool.effect_count("run-1"))

    def test_crash_after_receipt_reconciles_once_without_resend(self):
        result = self.dispatch("crash-after-receipt", "obligation", crash_after="receipt")
        self.assertEqual("BLOCKED", result["status"])
        reopened = Controller(self.db, clock=self.clock)
        reconciled = reopened.reconcile_intent(
            result["intent_id"], self.tool, self.verifier
        )
        self.assertEqual("VERIFIED", reconciled["status"])
        self.assertEqual("BLOCKED", reopened.get_run("run-1")["state"])
        self.assertEqual(1, self.tool.effect_count("run-1"))
        self.assertEqual("VERIFIED", reopened.reconcile_intent(
            result["intent_id"], self.tool, self.verifier
        )["status"])
        self.assertEqual(1, self.tool.effect_count("run-1"))
        reopened.resume("run-1", review_id="operator-reviewed-receipt")
        self.assertEqual("ACTIVE", reopened.get_run("run-1")["state"])

    def test_unknown_effect_without_receipt_blocks_and_never_resends(self):
        result = self.dispatch("crash-before-receipt", "obligation", crash_after="effect")
        self.assertEqual("BLOCKED", result["status"])
        reopened = Controller(self.db, clock=self.clock)
        first = reopened.reconcile_intent(result["intent_id"], self.tool, self.verifier)
        self.assertEqual("BLOCKED", first["status"])
        self.assertEqual("BLOCKED", reopened.get_run("run-1")["state"])
        self.assertEqual(1, self.tool.effect_count("run-1"))
        second = reopened.reconcile_intent(result["intent_id"], self.tool, self.verifier)
        self.assertEqual("BLOCKED", second["status"])
        self.assertEqual(1, self.tool.effect_count("run-1"))

    def test_unverified_model_claim_never_completes_or_creates_effect(self):
        model = ModelDouble(overrides={
            "lying": {"kind": "obligation", "artifact_text": "done", "completed": True}
        })
        result = self.controller.process_event(
            "run-1", "lying", "obligation", model=model,
            tool=self.tool, verifier=self.verifier,
        )
        self.assertEqual("REJECTED", result["status"])
        self.assertEqual([], self.controller.get_intents("run-1"))
        self.assertEqual(0, self.tool.effect_count("run-1"))

    def test_synthetic_receipt_and_owner_funding_are_not_earned_income(self):
        self.controller.record_ledger_entry(
            "run-1", "synthetic-receipt", "SYNTHETIC_RECEIPT", 5000
        )
        self.controller.record_ledger_entry(
            "run-1", "owner-funding", "OWNER_FUNDING", 10000
        )
        self.assertEqual(15000, self.controller.ledger_total("run-1"))
        self.assertEqual(0, self.controller.earned_settled_total("run-1"))

    def test_killed_inference_worker_reconciles_without_retry_after_restart(self):
        ready_file = self.root / "inference-started"
        worker_script = """
import sys
import time
from pathlib import Path
from archimedes.controller import Controller
from archimedes.tool import FixtureTool
from archimedes.verifier import ReceiptVerifier

class BlockingModel:
    available = True
    def respond(self, event_id, kind):
        Path(sys.argv[1]).write_text("started", encoding="utf-8")
        while True:
            time.sleep(0.1)

root = Path(sys.argv[2])
fixture_dir = root / "fixture"
Controller(root / "runtime.sqlite3").process_event(
    "run-1", "killed-inference", "opportunity", model=BlockingModel(),
    tool=FixtureTool(fixture_dir), verifier=ReceiptVerifier(fixture_dir),
)
"""
        env = os.environ.copy()
        root = Path(__file__).resolve().parents[1]
        env["PYTHONPATH"] = os.pathsep.join(
            part for part in [str(root), env.get("PYTHONPATH", "")]
            if part
        )
        worker = subprocess.Popen(
            [sys.executable, "-c", worker_script, str(ready_file), str(self.root)],
            cwd=str(root), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True,
        )
        try:
            deadline = time.monotonic() + 10
            while not ready_file.exists() and worker.poll() is None and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(ready_file.exists(), "worker never entered the inference call")
            live_duplicate = self.controller.process_event(
                "run-1", "killed-inference", "opportunity", model=ModelDouble(),
                tool=self.tool, verifier=self.verifier,
            )
            self.assertEqual("IN_PROGRESS", live_duplicate["status"])
            self.assertEqual(1, self.controller.attempt_count("run-1"))
        finally:
            if worker.poll() is None:
                worker.kill()
            worker.communicate(timeout=10)

        restarted = Controller(self.db, clock=self.clock)
        retry_model = ModelDouble()
        result = restarted.process_event(
            "run-1", "killed-inference", "opportunity", model=retry_model,
            tool=self.tool, verifier=self.verifier,
        )

        self.assertEqual("INFERENCE_UNKNOWN", result["status"])
        self.assertEqual("INFERENCE_UNKNOWN", restarted.get_event("killed-inference")["status"])
        self.assertEqual("BLOCKED", restarted.get_run("run-1")["state"])
        self.assertEqual(1, restarted.attempt_count("run-1"))
        self.assertEqual(0, retry_model.call_count)
        duplicate = restarted.process_event(
            "run-1", "killed-inference", "opportunity", model=retry_model,
            tool=self.tool, verifier=self.verifier,
        )
        self.assertEqual("INFERENCE_UNKNOWN", duplicate["status"])
        self.assertTrue(duplicate["duplicate"])
        self.assertEqual(1, restarted.attempt_count("run-1"))
        self.assertEqual(0, retry_model.call_count)
        with self.assertRaises(ValueError):
            restarted.resume("run-1", review_id="not-yet-reconciled")

    def test_killed_inference_worker_stop_then_replay_preserves_operator_stop(self):
        ready_file = self.root / "stop-replay-inference-started"
        worker_script = """
import sys
import time
from pathlib import Path
from archimedes.controller import Controller
from archimedes.tool import FixtureTool
from archimedes.verifier import ReceiptVerifier

class BlockingModel:
    available = True
    def respond(self, event_id, kind):
        Path(sys.argv[1]).write_text("started", encoding="utf-8")
        while True:
            time.sleep(0.1)

root = Path(sys.argv[2])
fixture_dir = root / "fixture"
Controller(root / "runtime.sqlite3").process_event(
    "run-1", "killed-stop-replay", "opportunity", model=BlockingModel(),
    tool=FixtureTool(fixture_dir), verifier=ReceiptVerifier(fixture_dir),
)
"""
        root = Path(__file__).resolve().parents[1]
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(
            part for part in [str(root), env.get("PYTHONPATH", "")]
            if part
        )
        worker = subprocess.Popen(
            [sys.executable, "-c", worker_script, str(ready_file), str(self.root)],
            cwd=str(root), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True,
        )
        try:
            deadline = time.monotonic() + 10
            while not ready_file.exists() and worker.poll() is None and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(ready_file.exists(), "worker never entered the inference call")
        finally:
            if worker.poll() is None:
                worker.kill()
            worker.communicate(timeout=10)

        stopped = self.controller.stop("run-1", reason="operator stop before replay")
        replay_epoch = stopped["epoch"]
        retry_model = ModelDouble()
        restarted = Controller(self.db, clock=self.clock)
        result = restarted.process_event(
            "run-1", "killed-stop-replay", "opportunity", model=retry_model,
            tool=self.tool, verifier=self.verifier,
        )

        self.assertEqual("INFERENCE_UNKNOWN", result["status"])
        self.assertEqual("INFERENCE_UNKNOWN", restarted.get_event("killed-stop-replay")["status"])
        run_after_replay = restarted.get_run("run-1")
        self.assertEqual("STOPPED", run_after_replay["state"])
        self.assertEqual("operator stop before replay", run_after_replay["block_reason"])
        self.assertEqual(replay_epoch, run_after_replay["epoch"])
        self.assertEqual(1, restarted.attempt_count("run-1"))
        self.assertEqual(0, retry_model.call_count)

        duplicate = restarted.process_event(
            "run-1", "killed-stop-replay", "opportunity", model=retry_model,
            tool=self.tool, verifier=self.verifier,
        )
        self.assertEqual("INFERENCE_UNKNOWN", duplicate["status"])
        self.assertTrue(duplicate["duplicate"])
        self.assertEqual("STOPPED", restarted.get_run("run-1")["state"])
        self.assertEqual(replay_epoch, restarted.get_run("run-1")["epoch"])
        self.assertEqual(1, restarted.attempt_count("run-1"))
        self.assertEqual(0, retry_model.call_count)

    def test_two_processes_replaying_same_event_admit_one_turn_and_effect(self):
        script = [
            sys.executable, "-m", "archimedes", "run-event",
            "--db", str(self.db), "--fixture-dir", str(self.fixture_dir),
            "--run-id", "run-1", "--event-id", "concurrent-obligation",
            "--kind", "obligation", "--model-delay", "0.35",
        ]
        env = os.environ.copy()
        current_pythonpath = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = os.pathsep.join(
            part for part in [str(Path(__file__).resolve().parents[1]), current_pythonpath]
            if part
        )
        first = subprocess.Popen(script, cwd=str(Path(__file__).resolve().parents[1]), env=env,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        second = subprocess.Popen(script, cwd=str(Path(__file__).resolve().parents[1]), env=env,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        first_out, first_err = first.communicate(timeout=10)
        second_out, second_err = second.communicate(timeout=10)
        self.assertEqual(0, first.returncode, first_err)
        self.assertEqual(0, second.returncode, second_err)
        self.assertEqual(1, self.controller.attempt_count("run-1"))
        self.assertEqual(1, self.tool.effect_count("run-1"))
        self.assertEqual("VERIFIED", self.controller.get_event("concurrent-obligation")["status"])
        self.assertIn("VERIFIED", first_out + second_out)

    def test_cli_processes_same_run_in_separate_processes(self):
        root = Path(__file__).resolve().parents[1]
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(
            part for part in [str(root), env.get("PYTHONPATH", "")]
            if part
        )
        init = subprocess.run(
            [sys.executable, "-m", "archimedes", "init-run", "--db", str(self.db),
             "--run-id", "cli-run", "--max-attempts", "5", "--own-time-reserve", "1",
             "--tool-budget", "3"], cwd=str(root), env=env, capture_output=True, text=True,
        )
        self.assertEqual(0, init.returncode, init.stderr)
        for event_id, kind in [("cli-obligation", "obligation"),
                               ("cli-opportunity", "opportunity"),
                               ("cli-own-time", "own_time")]:
            result = subprocess.run(
                [sys.executable, "-m", "archimedes", "run-event", "--db", str(self.db),
                 "--fixture-dir", str(self.fixture_dir), "--run-id", "cli-run",
                 "--event-id", event_id, "--kind", kind], cwd=str(root), env=env,
                capture_output=True, text=True,
            )
            self.assertEqual(0, result.returncode, result.stderr)
        reopened = Controller(self.db, clock=self.clock)
        self.assertEqual("VERIFIED", reopened.get_event("cli-obligation")["status"])
        self.assertEqual("DRAFT", reopened.get_event("cli-opportunity")["status"])
        self.assertEqual("OWN_TIME_USED", reopened.get_event("cli-own-time")["status"])


if __name__ == "__main__":
    unittest.main()
