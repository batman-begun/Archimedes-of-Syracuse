from __future__ import annotations

import contextlib
import io
import os
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.deal_desk import canary, scheduled
from tools.deal_desk.runtime import RuntimeDenied


class ProfileBoundaryTests(unittest.TestCase):
    def test_entrypoints_reject_an_unpinned_same_basename_before_control_access(self):
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as temp:
            wrong = Path(temp) / 'archimedes'
            for module in (canary, scheduled):
                args = {'profile_home': wrong, 'monitor_script': 'deal_desk_canary_v1.py'}
                if module is scheduled:
                    args.update(control_path=wrong / 'control', db_path=wrong / 'pipeline')
                with self.subTest(module=module.__name__), patch.dict(os.environ, {'HERMES_HOME': str(wrong)}):
                    with patch.object(module, 'RuntimeControl') as control:
                        control.return_value.snapshot.return_value = {'state': 'PAUSED'}
                        with self.assertRaisesRegex(RuntimeDenied, 'profile_mismatch'):
                            module.main(**args)
                        control.assert_not_called()

    def test_installed_wrapper_rejects_same_basename_before_launch(self):
        wrapper = Path(os.environ['HERMES_HOME']) / 'scripts/deal_desk_production_v4.py'
        self.assertTrue(wrapper.is_file())
        namespace = runpy.run_path(str(wrapper), run_name='profile_boundary_test')
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as temp:
            wrong = Path(temp) / 'archimedes'
            (wrong / 'cache/scratch').mkdir(parents=True)
            with patch.dict(os.environ, {'HERMES_HOME': str(wrong)}), patch.object(sys, 'argv', [str(wrapper)]):
                with patch('tools.deal_desk.launcher.run_bounded', return_value=(0, '{}', None)) as launch:
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                        self.assertEqual(namespace['main'](), 2)
                    launch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
