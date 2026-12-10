import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import native_probe as n


class NativeBoundary(unittest.TestCase):
    def test_launch_is_fixed_native_profile_route_and_zero_toolset(self):
        command = n.command(Path('/a/query.txt'))
        self.assertEqual(['hermes', '--profile', 'archimedes', 'chat'], command[:4])
        for flag, value in [('--provider', 'openai-codex'), ('--model', 'gpt-6.2-sol'),
                            ('--toolsets', 'context_engine'), ('--max-turns', '1')]:
            self.assertEqual(value, command[command.index(flag) + 1])
        self.assertNotIn('--run-budget', command)
        self.assertNotIn('--ignore-rules', command)
        self.assertNotIn('--safe-mode', command)
        self.assertEqual('oneshot', command[command.index('--source') + 1])

    def test_attempt_is_persisted_before_launch_and_never_replayed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = {'type': 'result', 'exit_code': 0, 'session_id': 'actual-session', 'text': 'ok'}
            def launch(*args, **kwargs):
                self.assertTrue((root / 'attempts' / 'p01' / 'intent.json').exists())
                return subprocess.CompletedProcess(args[0], 0, json.dumps(result), '')
            with patch('native_probe.subprocess.run', side_effect=launch) as transport:
                report = n.run_one(root, 'p01', 'synthetic question')
                self.assertEqual('actual-session', report['session_id'])
                with self.assertRaises(n.ProbeBlocked):
                    n.run_one(root, 'p01', 'synthetic question')
                self.assertEqual(1, transport.call_count)

    def test_timeout_is_uncertain_not_retried(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch('native_probe.subprocess.run', side_effect=subprocess.TimeoutExpired('hermes', 120)) as transport:
                with self.assertRaises(n.ProbeBlocked):
                    n.run_one(root, 'p01', 'question')
                self.assertEqual(1, transport.call_count)
            report = json.loads((root / 'attempts' / 'p01' / 'record.json').read_text())
            self.assertEqual('timeout_uncertain', report['status'])
            with patch('native_probe.subprocess.run') as transport:
                with self.assertRaises(n.ProbeBlocked):
                    n.run_one(root, 'p02', 'question')
                transport.assert_not_called()


if __name__ == '__main__':
    unittest.main()
