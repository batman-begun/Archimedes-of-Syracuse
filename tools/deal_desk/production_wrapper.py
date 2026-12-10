"""Bounded V4 production monitor. No independent daemon or model calls."""
import json
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
REPOSITORY = Path(__file__).resolve().parents[2]
APPROVED_HOME = Path(os.environ.get('ARCHIMEDES_PROFILE_HOME', '/unconfigured/archimedes'))
MONITOR = 'deal_desk_production_v4.py'


def fence_native(*, stop=False):
    """Stop control first; only pause this deployment's exact owned native job."""
    from tools.deal_desk.production import ProductionControl
    from tools.deal_desk.runtime import RuntimeDenied
    root = APPROVED_HOME / 'goals/GOAL_1/deal-desk/runtime-v4'
    path = root / 'deployment.json'
    if path.stat().st_size > 16384:
        raise RuntimeError('deployment_invalid')
    manifest = json.loads(path.read_text())
    control = ProductionControl(root / 'control.sqlite3')
    if stop:
        try:
            control.transition('STOPPED')
        except RuntimeDenied:
            # Expiry remains terminal; it must not prevent owned timer cleanup.
            if control.snapshot()['state'] != 'EXPIRED':
                raise
    state = control.snapshot()
    if state['job_id'] != manifest['job_id']:
        raise RuntimeError('deployment_invalid')
    if state['state'] == 'ACTIVE':
        return None
    from cron.jobs import get_job, pause_job
    job = get_job(state['job_id'])
    if (job is None or job.get('id') != state['job_id']
            or job.get('monitor_script') != MONITOR):
        raise RuntimeError('job_mismatch')
    if job.get('enabled'):
        pause_job(state['job_id'], reason='V4 control inactive: ' + state['state'])
    job = get_job(state['job_id'])
    # Native pause retains next_run_at as schedule history; disabled/paused
    # and no unclaimed pending slot fence future fires, not an in-flight run.
    if (job is None or job.get('id') != state['job_id'] or job.get('monitor_script') != MONITOR
            or job.get('enabled') is not False
            or job.get('state') != 'paused' or job.get('pending_slot') is not None):
        raise RuntimeError('pause_unverified')
    return {'job_id': state['job_id'], 'control_state': state['state'],
            'enabled': job['enabled'], 'next_run_at': job.get('next_run_at')}


def terminal_payload(state):
    """Suppress this terminal tick by exact old hash, never a new sentinel.

    Native monitor compares stdout before deciding whether to call the model.
    Returning a new terminal message would spend an unapproved admission.
    """
    import hashlib
    from cron.jobs import get_job
    from tools.deal_desk.runtime import _strict_json
    payload = state.get('v4_wire_payload')
    job = get_job(state['job_id'])
    if (state.get('state') not in {'PAUSED', 'STOPPED', 'EXPIRED'}
            or not isinstance(payload, str) or not payload
            or len(payload.encode('utf-8')) > 6500
            or not job or job.get('id') != state['job_id']
            or job.get('monitor_script') != MONITOR
            or job.get('enabled') is not False or job.get('state') != 'paused'
            or job.get('pending_slot') is not None
            or (job.get('monitor_state') or {}).get('last_output_hash')
               != hashlib.sha256(payload.encode('utf-8')).hexdigest()):
        raise RuntimeError('terminal_suppression_unverified')
    wire = _strict_json(payload)
    if (not isinstance(wire, dict) or wire.get('type') != 'deal_desk_v4_context'
            or not isinstance(wire.get('batch'), dict)
            or wire['batch'].get('job_id') != state['job_id']):
        raise RuntimeError('terminal_suppression_unverified')
    return payload


def main():
    home = Path(os.environ.get('HERMES_HOME', '')).resolve()
    if home != APPROVED_HOME.resolve() or sys.version_info < (3, 11):
        print('deal_desk_profile_or_interpreter_rejected', file=sys.stderr)
        return 2
    scratch = home / 'cache/scratch'
    if not scratch.is_dir():
        print('deal_desk_scratch_missing', file=sys.stderr)
        return 2
    os.environ['TMPDIR'] = str(scratch)
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    sys.path.insert(0, str(REPOSITORY))
    if sys.argv[1:] == ['--stop']:
        try:
            print(json.dumps(fence_native(stop=True), sort_keys=True))
            return 0
        except Exception:
            print('deal_desk_stop_unverified', file=sys.stderr)
            return 2
    if sys.argv[1:] == ['--worker']:
        def deny_children(event, args):
            if event in {'subprocess.Popen', 'os.system', 'os.posix_spawn'}:
                raise RuntimeError('worker_children_rejected')
        sys.addaudithook(deny_children)
        try:
            from tools.deal_desk.production import main as run_production
            output = run_production(profile_home=home, approved_profile_home=APPROVED_HOME,
                                    monitor_script=MONITOR)
        except Exception as error:
            from tools.deal_desk.launcher import safe_worker_error
            print(safe_worker_error(error), file=sys.stderr)
            return 2
        print(output)
        return 0
    if sys.argv[1:]:
        print('deal_desk_arguments_rejected', file=sys.stderr)
        return 2
    try:
        inactive = fence_native()
        if inactive is not None:
            from tools.deal_desk.production import ProductionControl
            root = APPROVED_HOME / 'goals/GOAL_1/deal-desk/runtime-v4'
            print(terminal_payload(ProductionControl(root / 'control.sqlite3').snapshot()))
            return 0
    except Exception:
        print('deal_desk_lifecycle_cleanup_unverified', file=sys.stderr)
        return 2
    from tools.deal_desk.launcher import run_bounded
    code, output, error = run_bounded([sys.executable, str(Path(__file__).resolve()), '--worker'],
                                      scratch=scratch, seconds=130)
    if code:
        try:
            inactive = fence_native()
            if inactive is not None:
                from tools.deal_desk.production import ProductionControl
                root = APPROVED_HOME / 'goals/GOAL_1/deal-desk/runtime-v4'
                print(terminal_payload(ProductionControl(root / 'control.sqlite3').snapshot()))
                return 0
        except Exception:
            pass  # Never replace the original failure with a success sentinel.
        print(error, file=sys.stderr)
        return code
    print(output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
