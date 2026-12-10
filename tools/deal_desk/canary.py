"""Isolated synthetic timer fixture; never imports or calls real collectors."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from .runtime import RuntimeControl, RuntimeDenied, read_cron_receipt
from .scheduled import current_execution, poll_once
from .store import DealDeskStore


def fixture_collect(threads, cursors):
    expected = {'id': 'canary-thread', 'opportunity_id': 'canary-opportunity',
                'channel': 'colony', 'account': 'synthetic:no-account',
                'external_thread_id': 'synthetic:no-post'}
    if len(threads) != 1 or any(threads[0].get(k) != v for k, v in expected.items()):
        raise RuntimeDenied('fixture_thread_mismatch')
    stamp = '2026-12-04T00:00:00+00:00'
    event = {'event_id': 'synthetic:t002:canary-v1', 'channel': 'colony',
             'external_event_id': 'synthetic-event', 'thread_id': 'canary-thread',
             'body': 'SYNTHETIC TIMER TEST ONLY; no buyer message or commercial assent.',
             'kind': 'reply_candidate', 'correlation_status': 'ambiguous',
             'observed_at': stamp, 'created_at': stamp, 'evidence': {'synthetic': True}}
    return {'events': [] if cursors.get('canary-thread') else [event],
            'cursors': {'canary-thread': {'synthetic_seen': True}},
            'observations': [{'thread_id': 'canary-thread', 'checked_at': stamp,
                              'scope': {'synthetic': True, 'network': False}, 'complete': True}],
            'errors': []}


def validate_job(job, monitor_script, interpreter):
    if (not job or job.get('enabled') is not True or job.get('no_agent') is not False
            or job.get('enabled_toolsets') != [] or job.get('deliver') != 'local'
            or job.get('failure_deliver') != 'local' or job.get('catch_up') is not False
            or job.get('monitor_script') != monitor_script
            or job.get('interpreter') != interpreter
            or job.get('repeat', {}).get('times') != 4):
        raise RuntimeDenied('job_contract_mismatch')


def main(*, profile_home, monitor_script, approved_profile_home=None):
    """Require an independent profile pin supplied by trusted wrapper code."""
    home = Path(profile_home).resolve()
    if (approved_profile_home is None
            or home != Path(approved_profile_home).resolve()
            or home.name != 'archimedes'
            or Path(os.environ.get('HERMES_HOME', '')).resolve() != home):
        raise RuntimeDenied('profile_mismatch')
    fixture = home / 'goals/GOAL_1/deal-desk/synthetic-canary-v1'
    if fixture.resolve() != fixture or any((fixture / name).is_symlink()
                                         for name in ('control.sqlite3', 'pipeline.sqlite3')):
        raise RuntimeDenied('fixture_scope_rejected')
    control = RuntimeControl(fixture / 'control.sqlite3')
    state = control.snapshot()
    if state['state'] != 'ACTIVE':
        raise RuntimeDenied('inactive_control')
    if (state['max_polls'] != 4 or state['max_model_admissions'] != 2
            or not 0 < state['expires_at'] - time.time() <= 90 * 60):
        raise RuntimeDenied('fixture_budget_mismatch')
    from cron.jobs import get_job
    validate_job(get_job(state['job_id']), monitor_script, sys.executable)
    execution_id = current_execution(home, state['job_id'])
    if not (fixture / 'pipeline.sqlite3').is_file():
        raise RuntimeDenied('pipeline_missing')
    store = DealDeskStore(fixture / 'pipeline.sqlite3')
    try:
        return poll_once(control, store, {'colony': fixture_collect},
                         execution_id=execution_id,
                         readback=lambda jid, eid: read_cron_receipt(home, jid, eid))
    finally:
        store.close()
