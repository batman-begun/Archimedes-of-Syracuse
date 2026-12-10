from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

from archimedes.controller import Controller
from archimedes.model import ModelDouble, ModelUnavailable
from archimedes.tool import FixtureTool
from archimedes.verifier import ReceiptVerifier


SCRATCH = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes")) / "cache" / "scratch"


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
            cwd=str(self.root), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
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
            cwd=str(self.root), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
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
        first = subprocess.Popen(script, cwd=str(self.root), env=env,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        second = subprocess.Popen(script, cwd=str(self.root), env=env,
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
             "--tool-budget", "3"], cwd=str(self.root), env=env, capture_output=True, text=True,
        )
        self.assertEqual(0, init.returncode, init.stderr)
        for event_id, kind in [("cli-obligation", "obligation"),
                               ("cli-opportunity", "opportunity"),
                               ("cli-own-time", "own_time")]:
            result = subprocess.run(
                [sys.executable, "-m", "archimedes", "run-event", "--db", str(self.db),
                 "--fixture-dir", str(self.fixture_dir), "--run-id", "cli-run",
                 "--event-id", event_id, "--kind", kind], cwd=str(self.root), env=env,
                capture_output=True, text=True,
            )
            self.assertEqual(0, result.returncode, result.stderr)
        reopened = Controller(self.db, clock=self.clock)
        self.assertEqual("VERIFIED", reopened.get_event("cli-obligation")["status"])
        self.assertEqual("DRAFT", reopened.get_event("cli-opportunity")["status"])
        self.assertEqual("OWN_TIME_USED", reopened.get_event("cli-own-time")["status"])


class TerminalLifecycleTests(unittest.TestCase):
    STATES = ("STOPPED", "REVOKED", "EXPIRED")

    @contextmanager
    def lifecycle_case(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="archimedes-lifecycle-", dir=str(SCRATCH)) as directory:
            root = Path(directory)
            clock = FakeClock()
            controller = Controller(root / "runtime.sqlite3", clock=clock)
            controller.initialize_run("lifecycle", expires_at=clock() + 1)
            tool = FixtureTool(root / "fixture")
            verifier = ReceiptVerifier(root / "fixture")
            yield controller, tool, verifier, clock

    def terminalize(self, controller, state, tool, verifier, clock):
        if state == "STOPPED":
            controller.stop("lifecycle", reason="operator terminal stop")
        elif state == "REVOKED":
            controller.revoke("lifecycle", reason="operator terminal revoke")
        else:
            clock.advance(2)
            observed = controller.process_event(
                "lifecycle", "expiry-observer", "opportunity", model=ModelDouble(),
                tool=tool, verifier=verifier,
            )
            self.assertEqual("EXPIRED", observed["status"])
        return controller.get_run("lifecycle")

    def assert_terminal_closed(self, controller, before, tool, verifier):
        reopened = Controller(controller.db_path, clock=controller.clock)
        preserved_fields = (
            "state", "epoch", "block_reason", "own_time_status", "attempts_used",
            "flexible_used", "own_time_used", "tool_used", "policy",
        )
        for field in preserved_fields:
            self.assertEqual(before[field], reopened.get_run("lifecycle")[field], field)
        attempts = reopened.attempt_count("lifecycle")
        intents = reopened.get_intents("lifecycle")
        effects = tool.effect_count()
        for review_id in (None, "operator-reviewed-receipt"):
            with self.assertRaisesRegex(ValueError, "run is not resumable"):
                reopened.resume("lifecycle", review_id=review_id)
        model = ModelDouble()
        for kind in ("obligation", "opportunity", "own_time"):
            result = reopened.process_event(
                "lifecycle", "post-terminal-" + kind, kind, model=model,
                tool=tool, verifier=verifier,
            )
            self.assertEqual(before["state"], result["status"])
            self.assertFalse(result["admitted"])
        self.assertEqual(0, model.call_count)
        self.assertEqual(attempts, reopened.attempt_count("lifecycle"))
        self.assertEqual(intents, reopened.get_intents("lifecycle"))
        self.assertEqual(effects, tool.effect_count())
        for field in preserved_fields:
            self.assertEqual(before[field], reopened.get_run("lifecycle")[field], field)

    def test_late_model_errors_preserve_terminal_control_separately_from_event(self):
        for state in self.STATES:
            for error_class in (ModelUnavailable, RuntimeError):
                for kind in ("obligation", "own_time"):
                    with self.subTest(state=state, error=error_class.__name__, kind=kind):
                        with self.lifecycle_case() as (controller, tool, verifier, clock):
                            before = {}

                            def late_error(event_id, event_kind):
                                before.update(self.terminalize(controller, state, tool, verifier, clock))
                                raise error_class("synthetic late inference error")

                            model = ModelDouble(on_respond=late_error)
                            result = controller.process_event(
                                "lifecycle", "late-model-error", kind, model=model,
                                tool=tool, verifier=verifier,
                            )
                            self.assertEqual("INFERENCE_UNKNOWN", result["status"])
                            event = controller.get_event("late-model-error")
                            self.assertEqual("INFERENCE_UNKNOWN", event["status"])
                            self.assertEqual("synthetic late inference error", event["reason"])
                            self.assertEqual(1, model.call_count)
                            self.assertEqual(1, controller.attempt_count("lifecycle"))
                            self.assertEqual([], controller.get_intents("lifecycle"))
                            self.assertEqual(0, tool.effect_count())
                            self.assert_terminal_closed(controller, before, tool, verifier)
                            replay = controller.process_event(
                                "lifecycle", "late-model-error", kind, model=model,
                                tool=tool, verifier=verifier,
                            )
                            self.assertTrue(replay["duplicate"])
                            self.assertEqual("INFERENCE_UNKNOWN", replay["status"])
                            self.assertEqual(1, model.call_count)
                            self.assert_terminal_closed(controller, before, tool, verifier)

    def test_late_model_success_is_stale_for_every_terminal_state(self):
        for state in self.STATES:
            for kind in ("obligation", "opportunity", "own_time"):
                for malformed in (False, True):
                    with self.subTest(state=state, kind=kind, malformed=malformed):
                        with self.lifecycle_case() as (controller, tool, verifier, clock):
                            before = {}

                            def terminal_during_model(event_id, event_kind):
                                before.update(self.terminalize(controller, state, tool, verifier, clock))

                            model = ModelDouble(
                                on_respond=terminal_during_model,
                                overrides={"late-success": {}} if malformed else None,
                            )
                            result = controller.process_event(
                                "lifecycle", "late-success", kind, model=model,
                                tool=tool, verifier=verifier,
                            )
                            self.assertEqual("STALE_RESPONSE", result["status"])
                            self.assertEqual("STALE_RESPONSE", controller.get_event("late-success")["status"])
                            self.assertEqual([], controller.get_intents("lifecycle"))
                            self.assertEqual(1, model.call_count)
                            replay = controller.process_event(
                                "lifecycle", "late-success", kind, model=model,
                                tool=tool, verifier=verifier,
                            )
                            self.assertTrue(replay["duplicate"])
                            self.assertEqual("STALE_RESPONSE", replay["status"])
                            self.assertEqual(1, model.call_count)
                            self.assert_terminal_closed(controller, before, tool, verifier)

    def test_terminal_control_before_effect_prevents_dispatch(self):
        for state in self.STATES:
            with self.subTest(state=state):
                with self.lifecycle_case() as (controller, tool, verifier, clock):
                    before = {}

                    def terminal_before_dispatch():
                        before.update(self.terminalize(controller, state, tool, verifier, clock))

                    result = controller.process_event(
                        "lifecycle", "pre-effect", "obligation", model=ModelDouble(),
                        tool=tool, verifier=verifier, before_effect_dispatch=terminal_before_dispatch,
                    )
                    self.assertEqual(state, result["status"])
                    self.assertFalse(result["effect_admitted"])
                    self.assertEqual("REJECTED", controller.get_intents("lifecycle")[0]["status"])
                    self.assertEqual(0, tool.effect_count())
                    self.assert_terminal_closed(controller, before, tool, verifier)

    def test_inflight_tool_success_and_errors_cannot_reopen_terminal_run(self):
        for state in self.STATES:
            for outcome in ("success", "before-effect", "effect", "receipt"):
                with self.subTest(state=state, outcome=outcome):
                    with self.lifecycle_case() as (controller, tool, verifier, clock):
                        before = {}

                        def terminal_during_tool():
                            before.update(self.terminalize(controller, state, tool, verifier, clock))

                        class InFlightTool(FixtureTool):
                            def execute(self, intent_id, payload, crash_after=None):
                                terminal_during_tool()
                                if outcome == "before-effect":
                                    raise RuntimeError("synthetic transport error before fixture write")
                                return super().execute(
                                    intent_id, payload,
                                    crash_after=None if outcome == "success" else outcome,
                                )

                        inflight = InFlightTool(tool.root)
                        result = controller.process_event(
                            "lifecycle", "inflight-effect", "obligation", model=ModelDouble(),
                            tool=inflight, verifier=verifier,
                        )
                        self.assertEqual("VERIFIED" if outcome == "success" else "BLOCKED", result["status"])
                        self.assertEqual(0 if outcome == "before-effect" else 1, tool.effect_count())
                        self.assert_terminal_closed(controller, before, tool, verifier)
                        for _ in range(2):
                            reconciled = Controller(controller.db_path, clock=clock).reconcile_intent(
                                result["intent_id"], tool, verifier,
                            )
                            expected = "VERIFIED" if outcome in ("success", "receipt") else "BLOCKED"
                            self.assertEqual(expected, reconciled["status"])
                            intent = controller.get_intents("lifecycle")[0]
                            self.assertEqual("VERIFIED" if expected == "VERIFIED" else "RECONCILE", intent["status"])
                            self.assertEqual(expected, controller.get_event("inflight-effect")["status"])
                            self.assert_terminal_closed(controller, before, tool, verifier)

    def test_bad_receipt_reconciliation_keeps_terminal_control_and_can_record_late_proof(self):
        variants = ("missing", "malformed-json", "non-object", "wrong-intent", "wrong-digest", "wrong-scope")
        for state in self.STATES:
            for variant in variants:
                with self.subTest(state=state, receipt=variant):
                    with self.lifecycle_case() as (controller, tool, verifier, clock):
                        result = controller.process_event(
                            "lifecycle", "bad-receipt", "obligation", model=ModelDouble(),
                            tool=tool, verifier=verifier, crash_after="receipt",
                        )
                        self.assertEqual("BLOCKED", result["status"])
                        before = self.terminalize(controller, state, tool, verifier, clock)
                        path = tool.receipts / (result["intent_id"] + ".json")
                        original = path.read_text(encoding="utf-8")
                        receipt = json.loads(original)
                        if variant == "missing":
                            path.unlink()
                        elif variant == "malformed-json":
                            path.write_text("{", encoding="utf-8")
                        elif variant == "non-object":
                            path.write_text("[]", encoding="utf-8")
                        else:
                            field, value = {
                                "wrong-intent": ("intent_id", "0" * 32),
                                "wrong-digest": ("content_sha256", "0" * 64),
                                "wrong-scope": ("artifact_relpath", "../outside.txt"),
                            }[variant]
                            receipt[field] = value
                            path.write_text(json.dumps(receipt), encoding="utf-8")
                        for _ in range(2):
                            reopened = Controller(controller.db_path, clock=clock)
                            reconciled = reopened.reconcile_intent(result["intent_id"], tool, verifier)
                            self.assertEqual("BLOCKED", reconciled["status"])
                            intent = reopened.get_intents("lifecycle")[0]
                            self.assertEqual("RECONCILE", intent["status"])
                            self.assertTrue(intent["reason"])
                            self.assertEqual("BLOCKED", reopened.get_event("bad-receipt")["status"])
                            self.assert_terminal_closed(controller, before, tool, verifier)
                        path.write_text(original, encoding="utf-8")
                        self.assertEqual("VERIFIED", controller.reconcile_intent(
                            result["intent_id"], tool, verifier,
                        )["status"])
                        self.assertEqual(1, tool.effect_count())
                        self.assert_terminal_closed(controller, before, tool, verifier)

    def test_terminal_control_during_verification_preserves_success_or_uncertainty(self):
        for state in self.STATES:
            for fail in (False, True):
                with self.subTest(state=state, verifier_error=fail):
                    with self.lifecycle_case() as (controller, tool, verifier, clock):
                        before = {}

                        def terminal_during_verification():
                            before.update(self.terminalize(controller, state, tool, verifier, clock))

                        class InFlightVerifier(ReceiptVerifier):
                            def verify(self, intent, receipt):
                                terminal_during_verification()
                                if fail:
                                    raise RuntimeError("synthetic late verifier error")
                                return super().verify(intent, receipt)

                        result = controller.process_event(
                            "lifecycle", "late-verification", "obligation", model=ModelDouble(),
                            tool=tool, verifier=InFlightVerifier(tool.root),
                        )
                        self.assertEqual("BLOCKED" if fail else "VERIFIED", result["status"])
                        self.assert_terminal_closed(controller, before, tool, verifier)
                        reconciled = controller.reconcile_intent(result["intent_id"], tool, verifier)
                        self.assertEqual("VERIFIED", reconciled["status"])
                        self.assertEqual(1, tool.effect_count())
                        self.assert_terminal_closed(controller, before, tool, verifier)

    def test_reserved_inference_replay_preserves_terminal_control_for_each_owner_state(self):
        class AbandonedInference(BaseException):
            pass

        for state in self.STATES:
            for liveness in ("alive", "dead", "unknown"):
                with self.subTest(state=state, liveness=liveness):
                    with self.lifecycle_case() as (controller, tool, verifier, clock):
                        def abandon(event_id, kind):
                            raise AbandonedInference()

                        with self.assertRaises(AbandonedInference):
                            controller.process_event(
                                "lifecycle", "abandoned", "own_time", model=ModelDouble(on_respond=abandon),
                                tool=tool, verifier=verifier,
                            )
                        self.assertEqual("INFERENCE_RESERVED", controller.get_event("abandoned")["status"])
                        before = self.terminalize(controller, state, tool, verifier, clock)
                        model = ModelDouble()
                        with mock.patch.object(Controller, "_worker_liveness", return_value=liveness):
                            for _ in range(2):
                                result = controller.process_event(
                                    "lifecycle", "abandoned", "own_time", model=model,
                                    tool=tool, verifier=verifier,
                                )
                                self.assertEqual("IN_PROGRESS" if liveness == "alive" else "INFERENCE_UNKNOWN", result["status"])
                                self.assert_terminal_closed(controller, before, tool, verifier)
                        self.assertEqual(0, model.call_count)
                        self.assertEqual(1, controller.attempt_count("lifecycle"))

    def test_nonterminal_model_errors_still_block_and_require_resolution(self):
        for state in ("ACTIVE", "PAUSED"):
            for error_class in (ModelUnavailable, RuntimeError):
                with self.subTest(state=state, error=error_class.__name__):
                    with self.lifecycle_case() as (controller, tool, verifier, clock):
                        def late_error(event_id, kind):
                            if state == "PAUSED":
                                controller.pause("lifecycle")
                            raise error_class("synthetic unresolved inference")

                        result = controller.process_event(
                            "lifecycle", "normal-error", "opportunity", model=ModelDouble(on_respond=late_error),
                            tool=tool, verifier=verifier,
                        )
                        self.assertEqual("INFERENCE_UNKNOWN", result["status"])
                        run = controller.get_run("lifecycle")
                        self.assertEqual("BLOCKED", run["state"])
                        self.assertEqual("inference outcome uncertain", run["block_reason"])
                        self.assertEqual(1 if state == "ACTIVE" else 2, run["epoch"])
                        with self.assertRaisesRegex(ValueError, "unresolved inference/effect"):
                            controller.resume("lifecycle", review_id="cannot-resolve-by-review-id-alone")

    def test_valid_paused_and_blocked_review_semantics_remain_resumable(self):
        for state in ("PAUSED", "BLOCKED"):
            with self.subTest(state=state):
                with self.lifecycle_case() as (controller, tool, verifier, clock):
                    class PausingTool(FixtureTool):
                        def execute(self, intent_id, payload, crash_after=None):
                            controller.pause("lifecycle")
                            return super().execute(intent_id, payload, crash_after=crash_after)

                    result = controller.process_event(
                        "lifecycle", "reviewable-effect", "obligation", model=ModelDouble(),
                        tool=PausingTool(tool.root) if state == "PAUSED" else tool,
                        verifier=verifier, crash_after="receipt" if state == "BLOCKED" else None,
                    )
                    self.assertEqual(state, controller.get_run("lifecycle")["state"])
                    before = controller.get_run("lifecycle")
                    if state == "BLOCKED":
                        self.assertEqual("BLOCKED", result["status"])
                        with self.assertRaisesRegex(ValueError, "operator review_id"):
                            controller.resume("lifecycle")
                        with self.assertRaisesRegex(ValueError, "unresolved inference/effect"):
                            controller.resume("lifecycle", review_id="too-early")
                    self.assertEqual("VERIFIED", controller.reconcile_intent(
                        result["intent_id"], tool, verifier,
                    )["status"])
                    self.assertEqual(before, controller.get_run("lifecycle"))
                    if state == "BLOCKED":
                        with self.assertRaisesRegex(ValueError, "operator review_id"):
                            controller.resume("lifecycle")
                        controller.resume("lifecycle", review_id="reviewed-valid-fixture-proof")
                    else:
                        self.assertEqual("VERIFIED", result["status"])
                        controller.resume("lifecycle")
                    self.assertEqual("ACTIVE", controller.get_run("lifecycle")["state"])
                    self.assertIsNone(controller.get_run("lifecycle")["block_reason"])
                    follow_on = controller.process_event(
                        "lifecycle", "legitimate-follow-on", "opportunity", model=ModelDouble(),
                        tool=tool, verifier=verifier,
                    )
                    self.assertEqual("DRAFT", follow_on["status"])
                    self.assertEqual(1, tool.effect_count())


if __name__ == "__main__":
    unittest.main()
