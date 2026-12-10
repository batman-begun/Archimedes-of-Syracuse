from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.deal_desk import canary
from tools.deal_desk.runtime import RuntimeControl, RuntimeDenied


class CanaryTests(unittest.TestCase):
    def test_fixture_source_emits_once_and_never_uses_a_real_account(self):
        thread = {'id': 'canary-thread', 'opportunity_id': 'canary-opportunity',
                  'channel': 'colony', 'account': 'synthetic:no-account',
                  'external_thread_id': 'synthetic:no-post'}
        first = canary.fixture_collect([thread], {'canary-thread': None})
        self.assertEqual(len(first['events']), 1)
        self.assertIn('SYNTHETIC', first['events'][0]['body'])
        self.assertEqual(first['events'][0]['correlation_status'], 'ambiguous')
        self.assertEqual(canary.fixture_collect([thread], first['cursors'])['events'], [])
        self.assertTrue(first['observations'][0]['scope']['synthetic'])

    def test_fixture_source_rejects_any_real_or_additional_thread(self):
        for threads in ([], [{'id': 'real-thread'}], [{'id': 'canary-thread'}, {}]):
            with self.subTest(threads=threads), self.assertRaises(RuntimeDenied):
                canary.fixture_collect(threads, {})

    def test_native_job_requires_all_finite_zero_tool_local_gates(self):
        job = {'enabled': True, 'no_agent': False, 'enabled_toolsets': [],
               'deliver': 'local', 'failure_deliver': 'local', 'catch_up': False,
               'monitor_script': 'deal_desk_canary_v1.py',
               'interpreter': sys.executable, 'repeat': {'times': 4, 'completed': 0}}
        canary.validate_job(job, 'deal_desk_canary_v1.py', sys.executable)
        changes = [('enabled', False), ('no_agent', True), ('enabled_toolsets', None),
                   ('enabled_toolsets', ['terminal']), ('deliver', 'origin'),
                   ('failure_deliver', 'origin'), ('catch_up', True),
                   ('monitor_script', 'other.py'), ('interpreter', '/usr/bin/python3'),
                   ('repeat', {'times': None}), ('repeat', {'times': 5})]
        for field, value in changes:
            with self.subTest(field=field, value=value), self.assertRaises(RuntimeDenied):
                canary.validate_job({**job, field: value}, 'deal_desk_canary_v1.py',
                                    sys.executable)

    def test_stopped_fixture_control_blocks_before_native_job_or_source(self):
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as temp:
            home = Path(temp) / 'archimedes'
            fixture = home / 'goals/GOAL_1/deal-desk/synthetic-canary-v1'
            fixture.mkdir(parents=True)
            control = RuntimeControl(fixture / 'control.sqlite3')
            control.initialize(job_id='fixture-job', expires_at=time.time() + 600,
                               max_polls=4, max_model_admissions=2)
            control.transition('STOPPED')
            with patch.dict(os.environ, {'HERMES_HOME': str(home)}):
                with self.assertRaisesRegex(RuntimeDenied, 'inactive_control'):
                    canary.main(profile_home=home, monitor_script='deal_desk_canary_v1.py',
                                approved_profile_home=home)
            self.assertEqual(control.snapshot()['state'], 'STOPPED')
            self.assertFalse((fixture / 'pipeline.sqlite3').exists())


if __name__ == '__main__':
    unittest.main()
