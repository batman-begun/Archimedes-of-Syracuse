"""Local synthetic transport fixtures, not claims about gateway results."""
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest


MODULE = Path(__file__).parents[1] / "keep_pilot_attached.py"
SCRATCH = Path(os.environ['HERMES_HOME']) / 'cache/scratch'


class KeeperTests(unittest.TestCase):
    def test_attaches_without_submitting_a_prompt_and_expires(self):
        self.assertTrue(MODULE.exists(), 'Bounded keeper has not been implemented')
        spec = importlib.util.spec_from_file_location('pilot_keeper', MODULE)
        keeper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(keeper)
        with tempfile.TemporaryDirectory(dir=SCRATCH, prefix='keeper-test-') as td:
            home = Path(td)
            work = home / 'awareness'
            work.mkdir()
            checkpoint = work / 'checkpoint.json'
            checkpoint.write_text('{"lifecycle":"ACTIVE_PILOT"}')
            original = checkpoint.read_bytes()
            received = []
            class LocalSocket:
                def send(self, data):
                    message = json.loads(data)
                    received.append(message)
                    self.reply = json.dumps({'id': message['id'], 'result': {
                        'session_id': 'fixture-session', 'info': {
                            'profile_id': str(home), 'cwd': str(work), 'source': 'tui',
                            'enabled_toolsets': ['file', 'skills', 'session_search', 'heartbeat2']}}})
                def recv(self, timeout):
                    if self.reply is not None:
                        value, self.reply = self.reply, None
                        return value
                    time.sleep(min(timeout, 0.01))
                    raise TimeoutError
            reason = keeper.hold_session(
                LocalSocket(), session_id='fixture-session', profile_home=home,
                checkpoint_path=checkpoint, status_path=work/'keeper_status.json',
                deadline=time.time()+0.03)
            self.assertEqual(reason, 'expired')
            self.assertEqual([m['method'] for m in received], ['session.resume'])
            self.assertEqual(checkpoint.read_bytes(), original)
            status = json.loads((work/'keeper_status.json').read_text())
            self.assertFalse(status['active'])
            self.assertEqual(status['reason'], 'expired')


    def test_terminal_lifecycle_never_attaches_or_rewrites_checkpoint(self):
        spec = importlib.util.spec_from_file_location('pilot_keeper', MODULE)
        keeper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(keeper)
        for state in ['STOPPED', 'REVOKED', 'EXPIRED', 'PAUSED', 'UNKNOWN']:
            with self.subTest(state=state), tempfile.TemporaryDirectory(dir=SCRATCH, prefix='keeper-stop-') as td:
                home = Path(td)
                work = home/'awareness'
                work.mkdir()
                cp = work/'checkpoint.json'
                cp.write_text(json.dumps({'lifecycle':state}))
                original = cp.read_bytes()
                reason = keeper.hold_session(None, session_id='fixture-session', profile_home=home,
                    checkpoint_path=cp, status_path=work/'keeper_status.json', deadline=time.time()+1)
                self.assertEqual(reason, 'lifecycle_not_active')
                self.assertEqual(cp.read_bytes(), original)

    def test_refuses_a_lifetime_above_three_days(self):
        spec = importlib.util.spec_from_file_location('pilot_keeper', MODULE)
        keeper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(keeper)
        with tempfile.TemporaryDirectory(dir=SCRATCH, prefix='keeper-limit-') as td:
            home = Path(td)
            with self.assertRaises(ValueError):
                keeper.hold_session(None, session_id='fixture-session', profile_home=home,
                    checkpoint_path=home/'awareness/checkpoint.json',
                    status_path=home/'awareness/keeper_status.json', deadline=time.time()+259202)


if __name__ == '__main__':
    unittest.main()
