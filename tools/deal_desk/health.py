"""Offline, read-only liveness/coverage inspection; no adapter/config imports.

An enabled schedule is not proof of fresh reads. Effective expiry is derived,
not persisted. This command never restarts or cleans up an expired deployment.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

APPROVED_HOME = Path(os.environ.get('ARCHIMEDES_PROFILE_HOME', '/unconfigured/archimedes'))


def summarize_sources(rows, *, now, stale_after):
    channels = {}
    for row in rows:
        channel = row['channel']
        status = channels.setdefault(channel, dict(tracked=0, fresh_complete=0, incomplete=0,
            stale=0, never_checked=0, invalid_timestamp=0, last_check_utc=None))
        status['tracked'] += 1
        stamp = row['checked_at']
        if stamp is None:
            status['never_checked'] += 1
            continue
        try:
            moment = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
            if moment.tzinfo is None:
                raise ValueError('timezone_required')
            seconds = moment.timestamp()
            if not math.isfinite(seconds) or seconds > now + 60:
                raise ValueError('timestamp_invalid')
        except (ValueError, TypeError, OverflowError):
            status['invalid_timestamp'] += 1
            continue
        canonical = moment.astimezone(timezone.utc).isoformat()
        if status['last_check_utc'] is None or canonical > status['last_check_utc']:
            status['last_check_utc'] = canonical
        if now - seconds > stale_after:
            status['stale'] += 1
        try:
            errors = json.loads(row['errors_json'])
        except (ValueError, TypeError):
            errors = ['unknown']
        if row['complete'] != 1 or not isinstance(errors, list) or errors:
            status['incomplete'] += 1
        elif now - seconds <= stale_after:
            status['fresh_complete'] += 1
    return channels


def _readonly(path, home):
    if path.is_symlink() or not path.resolve().is_relative_to(home) or not path.is_file():
        raise ValueError('health_state_scope')
    connection = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=2)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA query_only=ON')
    return connection


def inspect_health(profile_home, *, approved_home, now=None, stale_after=600):
    home = Path(profile_home).resolve()
    now = time.time() if now is None else now
    if (home != Path(approved_home).resolve() or not math.isfinite(now)
            or type(stale_after) is not int or not 1 <= stale_after <= 86400):
        raise ValueError('health_scope_or_clock')
    desk = home / 'goals/GOAL_1/deal-desk'
    with closing(_readonly(desk / 'runtime-v4/control.sqlite3', home)) as db:
        row = db.execute('SELECT data FROM control').fetchone()
        state = json.loads(row['data'])
    with closing(_readonly(desk / 'pipeline.sqlite3', home)) as db:
        rows = db.execute('''SELECT t.channel,o.checked_at,o.complete,o.errors_json
            FROM threads t LEFT JOIN observations o ON o.id=(
                SELECT MAX(o2.id) FROM observations o2 WHERE o2.thread_id=t.id)
            WHERE t.monitor_enabled=1''').fetchall()
        events = dict(db.execute('SELECT status,COUNT(*) FROM events GROUP BY status').fetchall())
        queue = dict(db.execute('SELECT status,COUNT(*) FROM followup_queue GROUP BY status').fetchall())
        attempts = db.execute('SELECT COUNT(*) FROM followup_queue WHERE attempted_at IS NOT NULL').fetchone()[0]
    channels = summarize_sources(rows, now=now, stale_after=stale_after)
    jobs_path = home / 'cron/jobs.json'
    if jobs_path.is_symlink() or not jobs_path.resolve().is_relative_to(home) or jobs_path.stat().st_size > 2**20:
        raise ValueError('health_jobs_scope')
    jobs = json.loads(jobs_path.read_text())
    jobs = jobs if isinstance(jobs, list) else jobs['jobs']
    job = next((j for j in jobs if j.get('id') == state['job_id']), None)
    stored = state['state']
    effective = 'EXPIRED' if stored == 'ACTIVE' and now >= state['expires_at'] else stored
    healthy = bool(channels) and all(s['fresh_complete'] == s['tracked'] for s in channels.values())
    return dict(captured_at_utc=datetime.fromtimestamp(now, timezone.utc).isoformat(),
        stored_state=stored, effective_state=effective,
        native_state=job.get('state') if job else 'missing', native_enabled=job.get('enabled') if job else False,
        polls=state.get('polls'), model_admissions=state.get('model_admissions'),
        source_health='fresh_complete' if healthy else 'degraded', stale_after_seconds=stale_after,
        channels=channels, events=events, queue=queue, outbound_attempts=attempts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stale-after', type=int, default=600)
    args = parser.parse_args()
    try:
        report = inspect_health(os.environ.get('HERMES_HOME', ''), approved_home=APPROVED_HOME,
                                stale_after=args.stale_after)
    except Exception:
        print('{"error":"health_read_failed"}')
        return 2
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
