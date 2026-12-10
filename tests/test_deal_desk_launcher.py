from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=os.environ['TMPDIR'])
        self.addCleanup(self.temp.cleanup)
        self.scratch = Path(self.temp.name)

    def launch(self, code, **kw):
        from tools.deal_desk.launcher import run_bounded
        return run_bounded([sys.executable, '-c', code], scratch=self.scratch, **kw)

    def test_success_returns_only_bounded_stdout(self):
        result = self.launch("print('{\"status\":\"healthy_empty\"}')")
        self.assertEqual(result, (0, '{"status":"healthy_empty"}', None))

    def test_failure_never_exposes_worker_stderr_or_partial_stdout(self):
        result = self.launch("import sys; print('private partial'); "
                             "print('private exception detail',file=sys.stderr); sys.exit(7)")
        self.assertEqual(result, (2, '', 'worker_failed'))

    def test_oversize_stdout_is_not_truncated_into_model_input(self):
        result = self.launch("print('x'*6501)")
        self.assertEqual(result, (2, '', 'worker_output_cap'))

    def test_real_timeout_kills_and_reaps_the_worker(self):
        marker = self.scratch / 'pid'
        result = self.launch("import os,time;from pathlib import Path;"
                             f"Path({str(marker)!r}).write_text(str(os.getpid()));time.sleep(30)",
                             seconds=0.4)
        self.assertEqual(result, (2, '', 'worker_timeout'))
        self.assertTrue(marker.is_file())
        pid = int(marker.read_text())
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)

    def test_worker_cwd_is_explicit_scratch(self):
        result = self.launch("import os; print(os.getcwd())")
        self.assertEqual(Path(result[1]).resolve(), self.scratch.resolve())


if __name__ == '__main__':
    unittest.main()
