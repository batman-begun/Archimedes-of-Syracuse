"""Explicit sequential native work probes; no scheduling or automatic replay.

Application-admission guard only: native retries/fallback, billing and in-flight
provider cancellation are outside this local wrapper. A timeout blocks all later
admissions in this experiment until the operator reconciles the exact attempt.
"""

import fcntl
import hashlib
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

CAP = 20


class ProbeBlocked(RuntimeError):
    pass


def command(query_path):
    # This installed native toolset resolves to zero definitions; verify the
    # resulting persisted session as well. Empty CLI -t would instead use defaults.
    return ['hermes', '--profile', 'archimedes', 'chat', '--query-file', str(query_path),
            '--oneshot', '--format', 'stream-json', '--provider', 'openai-codex',
            '--model', 'gpt-6.2-sol', '--reasoning', 'low', '--max-turns', '1',
            '--toolsets', 'context_engine', '--source', 'oneshot']


def persist(path, text):
    with path.open('x', encoding='utf-8') as out:
        out.write(text)
        out.flush()
        os.fsync(out.fileno())


def run_one(root, ident, query):
    root = Path(root)
    if not re.fullmatch(r'[a-z][a-z0-9-]{0,60}', ident) or not isinstance(query, str) or not query.strip():
        raise ValueError('invalid attempt ID or query')
    root.mkdir(parents=True, exist_ok=True)
    with (root / '.probe.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _run_locked(root, ident, query)


def _run_locked(root, ident, query):
    attempts = root / 'attempts'
    attempts.mkdir(exist_ok=True)
    existing = list(attempts.iterdir())
    if len(existing) >= CAP or (attempts / ident).exists():
        raise ProbeBlocked('Admission cap or existing attempt; no replay.')
    for previous in existing:
        record = previous / 'record.json'
        if not record.exists() or json.loads(record.read_text()).get('status') != 'native_complete':
            raise ProbeBlocked('An earlier attempt is unresolved; no new admission.')
    target = attempts / ident
    target.mkdir()
    query_path = target / 'query.txt'
    persist(query_path, query)
    argv = command(query_path)
    stamp = datetime.now(timezone.utc).isoformat()
    persist(target / 'intent.json', json.dumps({
        'status': 'admitted', 'at': stamp, 'query_sha256': hashlib.sha256(query.encode()).hexdigest(),
        'command': argv, 'outer_client_timeout_seconds': 120,
        'native_existing_budget_seconds': 900, 'physical_request_cap': None,
    }, indent=2) + '\n')
    report = {'id': ident, 'status': 'uncertain', 'session_id': None}
    try:
        completed = subprocess.run(argv, capture_output=True, text=True, timeout=120, check=False)
        persist(target / 'stdout.jsonl', completed.stdout)
        persist(target / 'stderr.log', completed.stderr)
        events = [json.loads(line) for line in completed.stdout.splitlines() if line.strip()]
        results = [event for event in events if event.get('type') == 'result']
        if (completed.returncode != 0 or len(results) != 1
                or results[0].get('exit_code') != 0 or results[0].get('error')
                or not results[0].get('session_id')
                or any(event.get('type') in {'tool_use', 'tool_result'} for event in events)):
            report['status'] = 'native_invalid'
        else:
            report.update(status='native_complete', session_id=results[0]['session_id'], result=results[0])
    except subprocess.TimeoutExpired as exc:
        report['status'] = 'timeout_uncertain'
        for name, value in [('stdout.partial', exc.stdout), ('stderr.partial', exc.stderr)]:
            if value:
                persist(target / name, value.decode(errors='replace') if isinstance(value, bytes) else value)
    except (OSError, ValueError, TypeError) as exc:
        report.update(status='native_invalid', error_kind=type(exc).__name__)
    persist(target / 'record.json', json.dumps(report, indent=2) + '\n')
    if report['status'] != 'native_complete':
        raise ProbeBlocked('Native attempt did not verify; inspect private receipt, no retry.')
    return report
