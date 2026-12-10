"""Native cron integration. No import-time I/O, no independent scheduler.

Only current timer executions of an explicitly zero-tool, local native job may
enter main(). poll_once() is separately injectable for offline regression tests.
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import closing, suppress
from pathlib import Path

from .dispatcher import DealDeskDispatcher
from .runtime import RuntimeControl, RuntimeDenied, read_cron_receipt
from .store import DealDeskStore


def current_execution(profile_home, job_id):
    """Resolve exactly one started native timer execution, never a manual run."""
    path = Path(profile_home) / 'cron' / 'executions.db'
    try:
        with closing(sqlite3.connect(path.absolute().as_uri() + '?mode=ro',
                                     uri=True, timeout=2)) as conn:
            rows = conn.execute(
                "SELECT id,source,scheduled_instant,started_at FROM executions "
                "WHERE job_id=? AND status IN ('claimed','running') LIMIT 2",
                (job_id,)).fetchall()
        if (len(rows) != 1 or rows[0][1] != 'builtin'
                or not rows[0][2] or not rows[0][3]):
            raise RuntimeDenied('timer_execution_required')
        return rows[0][0]
    except (OSError, sqlite3.Error):
        raise RuntimeDenied('execution_unavailable') from None


def poll_once(control, store, adapters, *, execution_id, readback):
    """One owner-fenced collect/commit/ack/monitor pass; never calls a model."""
    token = control.claim('native:' + execution_id, lease_seconds=150)
    try:
        control.admit_poll(token)
        control.acknowledge(token, store.connection, readback=readback)

        def guard():
            control.guard(token)
            return True

        def apply(result):
            return control.commit(token, store.connection,
                                  lambda conn: store.apply_collection(result, commit=False))

        result = DealDeskDispatcher(store, adapters).run(
            run_id='cron:' + execution_id, guard=guard, apply_collection=apply)
        return control.monitor(token, store.pending_events(), errors=result['errors'],
                               execution_id=execution_id)
    finally:
        with suppress(RuntimeDenied):
            control.release(token)


def main(*, profile_home, control_path, db_path, monitor_script, approved_profile_home=None):
    """Require a trusted wrapper's independent profile pin, never an env echo."""
    home = Path(profile_home).resolve()
    if (approved_profile_home is None
            or home != Path(approved_profile_home).resolve()
            or home.name != 'archimedes'
            or Path(os.environ.get('HERMES_HOME', '')).resolve() != home):
        raise RuntimeDenied('profile_mismatch')
    for path in (control_path, db_path):
        if not Path(path).resolve().is_relative_to(home / 'goals/GOAL_1/deal-desk'):
            raise RuntimeDenied('state_scope_rejected')
    control = RuntimeControl(control_path)
    snapshot = control.snapshot()
    if snapshot['state'] != 'ACTIVE':
        raise RuntimeDenied('inactive_control')
    from cron.jobs import get_job
    job = get_job(snapshot['job_id'])
    if (not job or job.get('enabled') is not True or job.get('no_agent')
            or job.get('enabled_toolsets') != [] or job.get('deliver') != 'local'
            or job.get('monitor_script') != monitor_script
            or job.get('catch_up') is not False):
        raise RuntimeDenied('job_contract_mismatch')
    execution_id = current_execution(home, snapshot['job_id'])
    if not Path(db_path).is_file():
        raise RuntimeDenied('pipeline_missing')
    from . import colony_adapter, gmail_adapter
    store = DealDeskStore(db_path)
    try:
        # Schema preparation belongs to explicit build, not scheduled work.
        return poll_once(control, store,
                         {'colony': colony_adapter.collect, 'gmail': gmail_adapter.collect},
                         execution_id=execution_id,
                         readback=lambda jid, eid: read_cron_receipt(home, jid, eid))
    finally:
        store.close()
