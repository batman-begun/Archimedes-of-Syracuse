import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CLITest(unittest.TestCase):
    def test_isolated_demo_and_separate_render_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            def invoke(*args):
                return subprocess.run([sys.executable, '-B', str(ROOT / 'memory_cli.py'), *args],
                                      cwd=tmp, text=True, capture_output=True, check=True)
            self.assertTrue(json.loads(invoke('demo').stdout)['fixture']['promoted'])
            self.assertFalse(list(Path(tmp).iterdir()))
            dest = str(Path(tmp) / 'state.json')
            invoke('--state', dest, 'init')
            self.assertEqual('', invoke('--state', dest, 'render', '--lane', 'owned', '--scope', 'delivery').stdout)
            self.assertEqual([], json.loads(invoke('--state', dest, 'status').stdout)['active'])
