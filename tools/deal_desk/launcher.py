"""Bound the owned collector worker independently of profile cron settings.

The worker must not spawn descendants. Native cron additionally supervises the
whole script process tree. This helper never opens config, credentials or a DB.
"""
from __future__ import annotations

import math
import os
import selectors
import subprocess
import time
from pathlib import Path


_DENIAL_CODES = frozenset({
    'inactive_control', 'owner_busy', 'owner_fenced', 'control_unavailable',
    'poll_cap', 'profile_mismatch', 'production_control_inactive_or_changed',
    'production_manifest_invalid', 'production_source_changed',
    'production_wrapper_changed', 'production_job_contract_mismatch',
    'production_native_hash_binding', 'production_grant_changed',
    'production_model_cap', 'production_disposition_retry_cap',
    'production_pipeline_missing', 'production_output_cap', 'production_input_cap',
})
_ERROR_TYPES = frozenset({'ImportError', 'ModuleNotFoundError', 'PermissionError',
                          'TimeoutError', 'OSError', 'TypeError', 'ValueError', 'RuntimeError'})
_WORKER_ERRORS = frozenset({'worker_denied:' + code for code in _DENIAL_CODES}
                         | {'worker_failed:' + name for name in _ERROR_TYPES})


def safe_worker_error(error):
    """Only fixed local codes cross the worker boundary; never exception text."""
    from .runtime import RuntimeDenied
    if isinstance(error, RuntimeDenied) and error.args and error.args[0] in _DENIAL_CODES:
        return 'worker_denied:' + error.args[0]
    name = type(error).__name__
    return 'worker_failed:' + name if name in _ERROR_TYPES else 'worker_failed'


def run_bounded(argv, *, scratch, seconds=130):
    """Return (exit_code, output, generic_error); never expose partial failure."""
    if (not isinstance(argv, list) or not argv or not all(isinstance(v, str) for v in argv)
            or isinstance(seconds, bool) or not isinstance(seconds, (int, float))
            or not math.isfinite(seconds) or not 0 < seconds <= 130
            or not Path(scratch).is_dir()):
        raise ValueError('invalid_worker_contract')
    proc = None
    deadline = time.monotonic() + seconds
    try:
        proc = subprocess.Popen(argv, cwd=str(scratch), stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        assert proc.stdout is not None  # Guaranteed by stdout=PIPE.
        assert proc.stderr is not None
        output, errors = bytearray(), bytearray()
        with selectors.DefaultSelector() as selector:
            selector.register(proc.stdout, selectors.EVENT_READ, output)
            selector.register(proc.stderr, selectors.EVENT_READ, errors)
            while selector.get_map():
                remaining = deadline - time.monotonic()
                ready = selector.select(max(0, remaining))
                if remaining <= 0 or not ready:
                    return 2, '', 'worker_timeout'
                for key, _ in ready:
                    chunk = os.read(key.fd, 4096)
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    key.data.extend(chunk)
                    # One optional final newline; never truncate into model input.
                    if len(output) > 6501:
                        return 2, '', 'worker_output_cap'
                    if len(errors) > 512:
                        return 2, '', 'worker_error_cap'
        try:
            code = proc.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            return 2, '', 'worker_timeout'
        if code != 0:
            reason = errors.decode('utf-8', errors='replace').strip()
            return 2, '', reason if reason in _WORKER_ERRORS else 'worker_failed'
        text = output.decode('utf-8').strip()
        if len(text.encode('utf-8')) > 6500:
            return 2, '', 'worker_output_cap'
        return 0, text, None
    except (OSError, UnicodeError):
        return 2, '', 'worker_failed'
    finally:
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            if proc.stdout is not None:
                proc.stdout.close()
            if proc.stderr is not None:
                proc.stderr.close()
