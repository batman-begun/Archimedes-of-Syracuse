"""Bounded local viewer: never submits prompts, creates wakes, or rearms work."""
import argparse
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import time
from urllib.parse import urlparse


ALLOWED_TOOLSETS = {'file', 'skills', 'session_search', 'heartbeat2'}
MAX_SECONDS = 3 * 24 * 60 * 60


def hold_session(ws, *, session_id, profile_home, checkpoint_path, status_path, deadline):
    home = Path(profile_home).resolve()
    work = home / 'awareness'
    checkpoint_path = Path(checkpoint_path)
    status_path = Path(status_path)
    if checkpoint_path.resolve().parent != work or status_path.resolve().parent != work:
        raise ValueError('Pilot paths must be inside the selected profile awareness directory')
    remaining = deadline - time.time()
    if remaining > MAX_SECONDS:
        raise ValueError('Keeper lifetime exceeds three days')
    monotonic_deadline = time.monotonic() + max(0, remaining)
    reason = 'not_attached'
    status = {'active': False, 'pid': os.getpid(), 'session_id': session_id,
              'profile_home': str(home), 'expires_at_epoch': deadline}
    def save():
        status['updated_at'] = datetime.now(timezone.utc).isoformat()
        temp = status_path.with_name(status_path.name + f'.{os.getpid()}.tmp')
        temp.write_text(json.dumps(status, indent=2) + '\n')
        temp.replace(status_path)
    try:
        if remaining <= 0:
            reason = 'expired'
            return reason
        if json.loads(checkpoint_path.read_text()).get('lifecycle') != 'ACTIVE_PILOT':
            reason = 'lifecycle_not_active'
            return reason
        # A supported resume pins this exact local session; it does not start inference.
        ws.send(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'session.resume',
                            'params': {'session_id': session_id, 'source': 'tui',
                                       'omit_messages': True}}))
        while True:
            reply = json.loads(ws.recv(timeout=min(20, max(0.01, deadline-time.time()))))
            if reply.get('id') == 1:
                break
        if 'error' in reply:
            raise RuntimeError('Gateway refused the pilot resume')
        snapshot = reply['result']
        info = snapshot['info']
        if snapshot['session_id'] != session_id or Path(info['profile_id']).resolve() != home:
            raise ValueError('Resumed session identity or profile mismatch')
        if Path(info['cwd']).resolve() != work or info.get('source') != 'tui':
            raise ValueError('Unexpected pilot workspace or surface')
        if not set(info.get('enabled_toolsets', [])).issubset(ALLOWED_TOOLSETS):
            raise ValueError('Pilot tools exceed the permitted set')
        status.update(active=True, reason='attached', attached_at=datetime.now(timezone.utc).isoformat())
        save()
        while True:
            remaining = min(deadline-time.time(), monotonic_deadline-time.monotonic())
            if remaining <= 0:
                reason = 'expired'
                return reason
            if json.loads(checkpoint_path.read_text()).get('lifecycle') != 'ACTIVE_PILOT':
                reason = 'lifecycle_not_active'
                return reason
            try:
                ws.recv(timeout=min(5, remaining))  # consume events, never send model input
            except TimeoutError:
                pass
    except BaseException as exc:
        reason = type(exc).__name__
        raise
    finally:
        status.update(active=False, reason=reason)
        save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--session-id', required=True)
    parser.add_argument('--profile-home', required=True)
    parser.add_argument('--expires-at', required=True)
    args = parser.parse_args()
    home = Path(args.profile_home).resolve()
    if Path(os.environ['HERMES_HOME']).resolve() != home:
        raise ValueError('Active profile differs from requested pilot profile')
    deadline_date = datetime.fromisoformat(args.expires_at)
    if deadline_date.tzinfo is None:
        raise ValueError('Expiry requires an explicit timezone')
    deadline = deadline_date.timestamp()
    if not 0 < deadline-time.time() <= MAX_SECONDS:
        raise ValueError('Expiry must be in the next three days')
    work = home / 'awareness'
    with (work/'keeper.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # Single-use ticket is kept in memory, never printed or saved.
        proc = subprocess.run(['hermes', 'gateway', 'attach', '--json'], check=True,
                              capture_output=True, text=True, timeout=20)
        grant = json.loads(proc.stdout)
        target = urlparse(grant['url'])
        if target.scheme not in {'ws', 'wss'} or target.hostname not in {'127.0.0.1', 'localhost', '::1'}:
            raise ValueError('Keeper only connects to the local gateway')
        if target.path != '/api/ws':
            raise ValueError('Unexpected gateway endpoint')
        def stopped(signum, frame):
            raise KeyboardInterrupt
        signal.signal(signal.SIGTERM, stopped)
        from websockets.sync.client import connect
        with connect(grant['url'], subprotocols=grant['protocols'],
                     max_size=2*1024*1024, open_timeout=10) as ws:
            del grant
            print('Attached-viewer attempt; no prompts or schedule changes.', flush=True)
            reason = hold_session(ws, session_id=args.session_id, profile_home=home,
                                  checkpoint_path=work/'checkpoint.json',
                                  status_path=work/'keeper_status.json', deadline=deadline)
            print('Viewer ended: '+reason, flush=True)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('Viewer stopped; scheduler cancellation is a separate explicit action.', flush=True)
    except Exception as exc:
        # Exception messages can contain connection credentials; report only the type.
        print('Viewer failed closed: '+type(exc).__name__, flush=True)
        raise SystemExit(1)
