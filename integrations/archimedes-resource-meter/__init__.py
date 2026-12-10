"""Profile-scoped, observe-only resource ledger. No prompt or tool mutation."""
import json
import logging
from pathlib import Path
from threading import Lock
from .meter import Meter

PLUGIN_HOME = Path(__file__).resolve().parents[2]
logger = logging.getLogger(__name__)


def register(ctx):
    from hermes_constants import get_hermes_home
    home = Path(get_hermes_home()).resolve()
    if home != PLUGIN_HOME.resolve():
        return
    meter = Meter(home / 'plugin-data/resource-meter/usage.sqlite3')
    observation_failure_count = 0
    failure_lock = Lock()

    def observer(phase, kind):
        def on_event(**payload):
            nonlocal observation_failure_count
            try:
                meter.record(phase, kind, **payload)
            except Exception:
                with failure_lock:
                    observation_failure_count += 1
                # Never log arbitrary request/error text from an observer payload.
                logger.warning('resource_meter_observation_failed; coverage incomplete')
        return on_event

    for hook, phase, kind in (
        ('pre_api_request', 'pre', 'main'),
        ('post_api_request', 'post', 'main'),
        ('api_request_error', 'error', 'main'),
        ('pre_auxiliary_call', 'pre', 'auxiliary'),
        ('post_auxiliary_call', 'post', 'auxiliary'),
    ):
        ctx.register_hook(hook, observer(phase, kind))

    def status(raw_args='', **kwargs):
        try:
            report = meter.summary()
        except Exception:
            report = {'status': 'UNAVAILABLE', 'coverage': 'UNKNOWN', 'cost_status': 'UNKNOWN'}
        with failure_lock:
            failures = observation_failure_count
        report.update(observation_failure_count=failures,
                      observation_failure_scope='process_local',
                      coverage_degraded=bool(failures or report.get('unkeyed_events')
                                             or report.get('correlation_diagnostics'))
                      or report.get('status') == 'UNAVAILABLE')
        return json.dumps(report, indent=2, sort_keys=True)

    ctx.register_command('resources', handler=status,
                         description='Read metadata-only observed resource usage; no inference or billing assumptions.')
