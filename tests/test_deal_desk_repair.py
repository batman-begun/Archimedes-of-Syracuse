"""Offline reproductions for expiry alerts and lost worker diagnostics."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from types import ModuleType
from typing import Any
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load_wrapper():
    candidate = ROOT / 'tools/deal_desk/production_wrapper.py'
    if not candidate.is_file():
        candidate = Path(os.environ['HERMES_HOME']) / 'scripts/deal_desk_production_v4.py'
    spec = importlib.util.spec_from_file_location('offline_repair_wrapper', candidate)
    wrapper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrapper)
    return wrapper


class ExpiryAlertRegressionTests(unittest.TestCase):
    def test_terminal_tick_replays_only_exact_native_payload_without_worker_or_model(self):
        import hashlib
        from tools.deal_desk.production import ProductionControl
        for terminal in ('EXPIRED', 'STOPPED', 'PAUSED'):
            with self.subTest(terminal=terminal), tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as tmp:
                wrapper = load_wrapper()
                home = Path(tmp) / 'archimedes'
                state_dir = home / 'goals/GOAL_1/deal-desk/runtime-v4'
                state_dir.mkdir(parents=True)
                (home / 'cache/scratch').mkdir(parents=True)
                (state_dir / 'deployment.json').write_text(json.dumps({'job_id': 'owned-fixture'}))
                clock = [1000]
                control = ProductionControl(state_dir / 'control.sqlite3', clock=lambda: clock[0])
                control.initialize(job_id='owned-fixture', expires_at=2000, max_polls=10, max_model_admissions=8)
                control.transition('ACTIVE')
                token = control.claim('fixture', lease_seconds=150)
                control.admit_poll(token)
                payload = control.signal(token, [], source_codes=['source_error'], action_state=[], execution_id='e1')
                control.release(token)
                if terminal == 'EXPIRED':
                    clock[0] = 2001
                else:
                    control.transition(terminal)
                job = dict(id='owned-fixture', enabled=True, state='scheduled', monitor_script=wrapper.MONITOR,
                           pending_slot={'at': 'retained'}, next_run_at='retained',
                           monitor_state={'last_output_hash': hashlib.sha256(payload.encode()).hexdigest()})
                native = ModuleType('cron.jobs')
                native.get_job = lambda ident: dict(job)
                def pause_job(ident, reason):
                    job.update(enabled=False, state='paused')
                    job.pop('pending_slot', None)
                native.pause_job = pause_job
                stdout, stderr = StringIO(), StringIO()
                with patch.object(wrapper, 'APPROVED_HOME', home), patch.dict(os.environ, {'HERMES_HOME': str(home)}), \
                        patch.object(sys, 'argv', [wrapper.__file__]), patch.object(sys, 'path', list(sys.path)), \
                        patch('tools.deal_desk.production.ProductionControl', return_value=control), \
                        patch('tools.deal_desk.launcher.run_bounded', return_value=(2, '', 'worker_failed')) as worker, \
                        patch.dict(sys.modules, {'cron': ModuleType('cron'), 'cron.jobs': native}), \
                        redirect_stdout(stdout), redirect_stderr(stderr):
                    code = wrapper.main()
                self.assertEqual(0, code, stderr.getvalue())
                self.assertEqual(payload, stdout.getvalue().strip())
                self.assertEqual('', stderr.getvalue())
                worker.assert_not_called()
                self.assertFalse(job['enabled'])
                self.assertEqual(terminal, control.snapshot()['state'])
                self.assertEqual(1, control.snapshot()['model_admissions'])

    def test_terminal_payload_hash_mismatch_fails_closed(self):
        wrapper = load_wrapper()
        self.assertTrue(callable(getattr(wrapper, 'terminal_payload', None)), 'Missing exact hash-bound terminal path')
        state = dict(state='EXPIRED', job_id='owned-fixture', v4_wire_payload='{"type":"deal_desk_v4_context"}')
        native = ModuleType('cron.jobs')
        native.get_job = lambda ident: dict(id='owned-fixture', enabled=False, state='paused',
            monitor_script=wrapper.MONITOR, monitor_state={'last_output_hash': '0' * 64})
        with patch.dict(sys.modules, {'cron': ModuleType('cron'), 'cron.jobs': native}):
            with self.assertRaises(RuntimeError):
                wrapper.terminal_payload(state)


class WorkerDiagnosticRegressionTests(unittest.TestCase):
    def test_source_degradation_and_recovery_change_signal_without_poll_noise(self):
        from tools.deal_desk.production import source_signal_codes
        threads = {'t': {'channel': 'gmail'}}
        partial: dict[str, Any] = dict(errors=['dsn_embedded_linkage_unknown'], observations=[dict(thread_id='t',
            complete=False, errors=['dsn_embedded_linkage_unknown'],
            flags={'reply_header_search_complete': True})])
        failed: dict[str, Any] = dict(errors=['imap_connect_failed'], observations=[dict(thread_id='t',
            complete=False, errors=['imap_connect_failed'],
            evidence={'source_health': {'phase': 'connect', 'error_class': 'timeout'}})])
        self.assertNotEqual(source_signal_codes(partial, threads), source_signal_codes(failed, threads))
        before = source_signal_codes(failed, threads)
        failed['observations'][0]['checked_at'] = 'new-poll-time'
        self.assertEqual(before, source_signal_codes(failed, threads))
        failed['observations'][0]['evidence']['source_health']['error_class'] = 'PRIVATE_SECRET'
        self.assertNotIn('PRIVATE_SECRET', str(source_signal_codes(failed, threads)))
        for malformed in (None, [], 'PRIVATE_SECRET', {'error_class': []}):
            failed['observations'][0]['evidence']['source_health'] = malformed
            self.assertNotIn('PRIVATE_SECRET', str(source_signal_codes(failed, threads)))

    def test_registry_validation_is_in_production_dependency_pins(self):
        from tools.deal_desk.production import SOURCE_FILES
        self.assertIn('channels.py', SOURCE_FILES)

    def launch(self, code):
        from tools.deal_desk.launcher import run_bounded
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as tmp:
            return run_bounded([sys.executable, '-S', '-c', code], scratch=Path(tmp), seconds=10)

    def test_allowlisted_worker_reason_survives_launcher(self):
        result = self.launch("import sys;print('worker_denied:production_source_changed',file=sys.stderr);sys.exit(2)")
        self.assertEqual((2, '', 'worker_denied:production_source_changed'), result)

    def test_secret_shaped_or_unknown_stderr_is_not_forwarded(self):
        for message in ('password=PRIVATE-TEST-SECRET', 'worker_denied:PRIVATE_TEST_SECRET', 'worker_failed:PRIVATE_TEST_SECRET'):
            with self.subTest(message=message):
                result = self.launch(f'import sys;print({message!r},file=sys.stderr);sys.exit(2)')
                self.assertEqual((2, '', 'worker_failed'), result)

    def test_stderr_flood_does_not_deadlock_or_leak(self):
        result = self.launch("import sys;sys.stderr.write('PRIVATE'*100000);sys.stderr.flush();sys.exit(2)")
        self.assertEqual(2, result[0])
        self.assertEqual('', result[1])
        self.assertNotIn('PRIVATE', result[2])
        self.assertNotEqual('worker_timeout', result[2])


if __name__ == '__main__':
    unittest.main()
