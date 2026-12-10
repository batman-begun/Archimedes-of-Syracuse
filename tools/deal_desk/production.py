"""Finite V4 production integration; no import-time I/O or credentials.

The native monitor is a trigger, not an action acknowledgment. Full inbound
records and business dispositions survive independently of model context.
"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
import os
from pathlib import Path

from .monitor import EVENT_FIELDS
from .runtime import RuntimeControl, RuntimeDenied, _json, _strict_json


def event_digest(events):
    records = [{key: event[key] for key in EVENT_FIELDS
                if key != 'status' and key in event} for event in events]
    records.sort(key=lambda event: event['event_id'])
    return hashlib.sha256(_json(records).encode('utf-8')).hexdigest()


def verify_disposition(batch, receipt):
    """Validate original persisted native bytes, never a model's success claim.

    Same execution/admission/result boundary as V3 verify_ack; V4 accepts a
    disposition, not permission to transmit arbitrary prose or complete a deal.
    """
    try:
        from datetime import datetime
        execution, admission = receipt['execution'], receipt['admission']
        jid, eid = batch['job_id'], batch['execution_id']
        if (execution['id'] != eid or execution['job_id'] != jid
                or execution['status'] != 'completed' or execution['error'] is not None
                or not execution['claimed_at'] or not execution['finished_at']
                or admission['request_id'] != f'cron:{jid}:{eid}'
                or admission['principal_id'] != 'cron-owner'
                or admission['status'] != 'terminal' or admission['outcome'] != 'completed'
                or not admission['admission_id'] or not admission['target_session_id']):
            return None
        finished = datetime.fromisoformat(execution['finished_at'])
        if finished.tzinfo is None or finished.timestamp() < batch['created_at']:
            return None
        saved = receipt['saved']['result']
        response, cron = saved['final_response'], saved['cron_result']
        if (saved['completed'] is not True or saved['failed'] is not False
                or saved.get('error') or saved.get('interrupted')
                or not isinstance(response, str) or len(response.encode('utf-8')) > 6500
                or not isinstance(cron, list) or len(cron) != 4
                or cron[0] is not True or not isinstance(cron[1], str)
                or cron[2] != response or cron[3] is not None):
            return None
        plan = _strict_json(response)
        expected = {key: batch[key] for key in
                    ('nonce', 'digest', 'event_ids', 'generation', 'job_id', 'execution_id')}
        if (not isinstance(plan, dict) or set(plan) != {'type', 'batch', 'decisions', 'summary_vi'}
                or plan['type'] != 'deal_desk_v4' or plan['batch'] != expected
                or type(plan['batch']['generation']) is not int
                or not isinstance(plan['summary_vi'], str) or len(plan['summary_vi']) > 1500
                or not isinstance(plan['decisions'], list)
                or len(plan['decisions']) != len(batch['event_ids'])):
            return None
        seen = set()
        for decision in plan['decisions']:
            if (not isinstance(decision, dict)
                    or set(decision) != {'event_id', 'action', 'draft', 'reason'}
                    or decision['event_id'] not in batch['event_ids']
                    or decision['event_id'] in seen
                    or decision['action'] not in
                       {'acknowledge_review', 'request_scope', 'decline', 'review_only'}
                    or not isinstance(decision['draft'], str) or len(decision['draft']) > 3000
                    or not isinstance(decision['reason'], str) or len(decision['reason']) > 512):
                return None
            seen.add(decision['event_id'])
        return {'decisions': plan['decisions'], 'summary_vi': plan['summary_vi'],
                'proof': dict(expected, admission_id=admission['admission_id'],
                              session_id=admission['target_session_id'],
                              response_sha256=hashlib.sha256(response.encode('utf-8')).hexdigest())}
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError, AttributeError):
        return None


def reconcile_pending(control, token, store, queue, *, grant, readback):
    """Archive a native disposition before ack; replay only these local writes.

    The original model output remains outside this DB. A crash after pipeline
    commit is reconciled using the same proof and immutable business queue row.
    """
    control.guard(token)
    batch = control.snapshot().get('v4_pending')
    if not batch:
        return False
    try:
        receipt = readback(batch['job_id'], batch['execution_id'])
    except Exception:
        return False
    plan = verify_disposition(batch, receipt)
    if plan is None:
        return False
    events = []
    for event_id in batch['event_ids']:
        cursor = store.connection.execute('SELECT * FROM events WHERE event_id=?', (event_id,))
        row = cursor.fetchone()
        if row is None:
            raise RuntimeDenied('production_event_missing')
        event = dict(row)
        event['evidence'] = _strict_json(event.pop('evidence_json'))
        if (event['status'] != 'pending' and not
                (event['status'] == 'acknowledged' and event['acknowledged_run_id'] == batch['execution_id'])):
            raise RuntimeDenied('production_event_ack_conflict')
        events.append(event)
    if event_digest(events) != batch['digest']:
        raise RuntimeDenied('production_event_changed')

    def guard():
        control.guard(token)
        return True

    queue.apply_disposition(events=events, threads=store.list_threads(),
                            decisions=plan['decisions'], grant=grant, guard=guard)
    archived = {row['event_id']: row for row in queue.review_queue()}
    if any(event_id not in archived or event_digest([archived[event_id]['event']]) != event_digest([event])
           for event_id, event in ((event['event_id'], event) for event in events)):
        raise RuntimeDenied('production_archive_mismatch')
    from datetime import datetime, timezone
    stamp = datetime.fromtimestamp(control.clock(), timezone.utc).isoformat()

    def ack(connection):
        for event_id in batch['event_ids']:
            connection.execute("UPDATE events SET status='acknowledged',acknowledged_run_id=?,acknowledged_at=? "
                               "WHERE event_id=? AND status='pending'", (batch['execution_id'], stamp, event_id))

    control.commit(token, store.connection, ack)
    with control._locked() as data:
        control._require(data, token)
        if data.get('v4_pending') != batch:
            raise RuntimeDenied('production_batch_fenced')
        data.update(v4_pending=None, v4_last_result=plan['proof'])
    return True


def source_signal_codes(result, threads):
    """Stable coverage transitions, not timestamp churn or exception prose.

    Previously every partial/failed source collapsed into the same two codes,
    so a connection outage could remain silent behind pre-existing DSN partial
    coverage. Admissions remain bounded by ProductionControl.signal().
    """
    from collections import Counter
    codes = []
    if result['errors']:
        codes.append('source_error')
    if any(not o.get('complete') for o in result['observations']):
        codes.append('source_incomplete')
    counts = Counter()
    categories = {'import_error', 'tls_verification_error', 'tls_error', 'dns_error',
        'timeout', 'connection_error', 'permission_error', 'file_not_found', 'os_error',
        'imap_abort', 'imap_protocol_error', 'invalid_value', 'invalid_type',
        'unexpected_error', 'http_error', 'json_decode_error', 'scope_rejected', 'deadline'}
    for observation in result['observations']:
        channel = threads[observation['thread_id']]['channel']
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,32}', channel):
            channel = 'other_' + hashlib.sha256(channel.encode()).hexdigest()[:12]
        errors = observation.get('errors', [])
        if observation.get('complete') is True and not errors:
            quality = 'complete'
        elif (errors == ['dsn_embedded_linkage_unknown']
              and observation.get('flags', {}).get('reply_header_search_complete') is True):
            quality = 'partial'
        else:
            quality = 'failed'
        counts[(channel, quality)] += 1
        detail = observation.get('evidence', {}).get('source_health')
        category = detail.get('error_class') if isinstance(detail, dict) else None
        if isinstance(category, str) and category in categories:
            codes.append(f'source_reason:{channel}:{category}')
    codes.extend(f'source_health:{channel}:{quality}:{count}'
                 for (channel, quality), count in sorted(counts.items()))
    return sorted(set(codes))


def poll_once(control, store, adapters, *, queue, grant, transport, execution_id,
              readback, grant_readback=None):
    """A bounded timer pass; sources first, then disposition/archive/send/signal."""
    from contextlib import suppress
    from .dispatcher import DealDeskDispatcher
    from .followup import _OPT_OUT
    token = control.claim('native:' + execution_id, lease_seconds=150)
    try:
        control.admit_poll(token)

        def guard():
            control.guard(token)
            if grant_readback is not None and grant_readback() != grant:
                raise RuntimeDenied('production_grant_changed')
            return True

        def apply(result):
            return control.commit(token, store.connection,
                                  lambda conn: store.apply_collection(result, commit=False))

        result = DealDeskDispatcher(store, adapters).run(
            run_id='v4:' + execution_id, guard=guard, apply_collection=apply)
        guard()
        reconciled = reconcile_pending(control, token, store, queue, grant=grant, readback=readback)
        if not reconciled:
            control.retry_pending(token, execution_id=execution_id, readback=readback)
        # Collection errors are plain source codes, duplicated in per-thread
        # observations when attributable. Reconcile multiplicities, not merely
        # names: an extra source-level error must not disappear behind one
        # thread's observation carrying the same code.
        from collections import Counter
        threads = {thread['id']: thread for thread in store.list_threads(eligible_only=True)}
        collected_threads, failed_threads = set(), set()
        attributed_errors = Counter()
        for observation in result['observations']:
            thread_id = observation['thread_id']
            errors = observation.get('errors', [])
            attributed_errors.update(errors)
            flags = observation.get('flags', {})
            scope = observation.get('scope', {})
            pagination = observation.get('pagination', {})
            coverage_only = (threads[thread_id]['channel'] == 'gmail'
                and observation.get('complete') is False
                and errors == ['dsn_embedded_linkage_unknown']
                and flags.get('reply_header_search_complete') is True
                and flags.get('original_exact_message_found') is True
                and scope.get('dsn_search') == 'exact_top_level_relation_headers_only'
                and scope.get('dsn_embedded_linkage') == 'unknown'
                and pagination.get('truncated') is False)
            if (observation.get('complete') is True and not errors
                    and not pagination.get('truncated')) or coverage_only:
                collected_threads.add(thread_id)
            else:
                failed_threads.add(thread_id)
        for error in Counter(result['errors']) - attributed_errors:
            code, separator, channel = error.partition(':')
            if (separator and code in {'adapter_missing', 'adapter_failed', 'adapter_scope_invalid'}
                    and channel in {thread['channel'] for thread in threads.values()}):
                failed_threads.update(thread_id for thread_id, thread in threads.items()
                                      if thread['channel'] == channel)
            else:
                # No reliable source/thread attribution remains: fail closed
                # for this poll, leaving rows and attempt budgets untouched.
                collected_threads.clear()

        # Retain stop requests even after their triage event was archived. An
        # unreadable reply may hide an opt-out; triage is not its resolution.
        def eligible(thread):
            if thread['id'] not in collected_threads or thread['id'] in failed_threads:
                return False
            # Read all persisted events, including archived triage, again at
            # the selected transport's last-mile gate. Never fence the queue
            # globally because a different buyer withdrew consent.
            return not any(event['thread_id'] == thread['id'] and
                           (event['kind'] == 'delivery_status'
                            or (event['kind'] == 'reply_candidate' and not event['body'].strip())
                            or _OPT_OUT.search(event['body'])
                            or _OPT_OUT.search(event['evidence'].get('subject', '')))
                           for event in store.list_events())

        if transport is not None:
            queue.drain(grant=grant, guard=guard, transport=transport, eligible=eligible)
        rows = queue.review_queue()
        state = [{'event_id': row['event_id'], 'status': row['status'],
                  'failure_reason': row['failure_reason']} for row in rows]
        return control.signal(token, store.pending_events(), source_codes=source_signal_codes(result, threads),
                              action_state=state, execution_id=execution_id)
    finally:
        with suppress(RuntimeDenied):
            control.release(token)


class ProductionControl(RuntimeControl):
    """Separate V4 state; never operates on the completed synthetic control."""

    def retry_pending(self, token, *, execution_id, readback):
        self.guard(token)
        batch = self.snapshot().get('v4_pending')
        if not batch or batch['execution_id'] == execution_id:
            return False
        try:
            receipt = readback(batch['job_id'], batch['execution_id'])
            execution, admission = receipt['execution'], receipt['admission']
            terminal = (execution['id'] == batch['execution_id']
                and execution['job_id'] == batch['job_id']
                and execution['status'] in {'completed', 'failed', 'interrupted'}
                and execution['finished_at'] and execution['claimed_at']
                and admission['principal_id'] == 'cron-owner'
                and admission['request_id'] == f"cron:{batch['job_id']}:{batch['execution_id']}"
                and admission['status'] == 'terminal')
        except (KeyError, TypeError, ValueError, RuntimeError):
            return False
        if not terminal or verify_disposition(batch, receipt) is not None:
            return False
        denied = False
        with self._locked() as data:
            self._require(data, token)
            if data.get('v4_pending') != batch:
                raise RuntimeDenied('production_batch_fenced')
            if (batch['generation'] >= data['max_batch_attempts']
                    or data['model_admissions'] >= data['max_model_admissions']):
                data.update(state='PAUSED', owner=None, reason='production_disposition_retry_cap')
                denied = True
            else:
                batch.update(generation=batch['generation'] + 1, execution_id=execution_id)
                wire = _strict_json(data['v4_wire_payload'])
                wire['batch'] = {key: batch[key] for key in
                    ('nonce', 'digest', 'event_ids', 'generation', 'job_id', 'execution_id')}
                data.update(v4_pending=batch, v4_wire_payload=_json(wire),
                            model_admissions=data['model_admissions'] + 1)
        if denied:
            raise RuntimeDenied('production_disposition_retry_cap')
        return True

    def signal(self, token, events, *, source_codes, action_state, execution_id):
        self.guard(token)
        if len(events) > 100 or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', execution_id):
            raise RuntimeDenied('production_input_cap')
        selected = sorted(events, key=lambda event: event['event_id'])[:3]
        if any(not re.fullmatch(r'[A-Za-z0-9_:.-]{1,128}', code) for code in source_codes):
            raise RuntimeDenied('production_source_code_invalid')
        context = _json({'events_digest': event_digest(events),
                         'source_codes': sorted(set(source_codes)),
                         'action_state': action_state})
        context_digest = hashlib.sha256(context.encode('utf-8')).hexdigest()
        exhausted = False
        with self._locked() as data:
            self._require(data, token)
            if data['polls'] == 0 or data.get('monitor_poll') == data['polls']:
                raise RuntimeDenied('production_poll_not_admitted')
            if (not data.get('v4_pending') and data.get('v4_last_context') != context_digest
                    and data['model_admissions'] >= data['max_model_admissions']):
                data.update(state='PAUSED', owner=None, reason='production_model_cap')
                exhausted = True
            else:
                data['monitor_poll'] = data['polls']
        if exhausted:
            raise RuntimeDenied('production_model_cap')
        with self._locked() as data:
            self._require(data, token)
            if data.get('v4_pending') or data.get('v4_last_context') == context_digest:
                return data['v4_wire_payload']
            if data['model_admissions'] >= data['max_model_admissions']:
                raise RuntimeDenied('production_model_cap')
            batch = {'nonce': uuid.uuid4().hex, 'digest': event_digest(selected),
                     'event_ids': [event['event_id'] for event in selected],
                     'generation': 1, 'job_id': data['job_id'],
                     'execution_id': execution_id}
            previews = []
            for event in selected:
                body = event.get('body', '')
                previews.append({key: event.get(key) for key in
                                 ('event_id', 'channel', 'thread_id', 'kind',
                                  'actor_id', 'correlation_status')})
                previews[-1].update(body_preview=body[:300],
                                    body_preview_truncated=len(body) > 300)
            output = _json({'type': 'deal_desk_v4_context', 'batch': batch,
                            'events': previews, 'source_codes': sorted(set(source_codes)),
                            'remaining_pending_count': len(events) - len(selected),
                            'action_state': action_state})
            if len(output.encode('utf-8')) > 6500:
                raise RuntimeDenied('production_output_cap')
            data.update(v4_pending=dict(batch, created_at=self.clock()),
                        v4_last_context=context_digest, v4_wire_payload=output,
                        model_admissions=data['model_admissions'] + 1)
            return output


SOURCE_FILES = ('production.py', 'followup.py', 'outbound.py', 'gmail_adapter.py',
                'colony_adapter.py', 'store.py', 'dispatcher.py', 'runtime.py',
                'monitor.py', 'launcher.py', 'scheduled.py', 'channels.py')


def main(*, profile_home, approved_profile_home, monitor_script):
    """Independently pinned native timer entrypoint. No schema creation here."""
    home = Path(profile_home).resolve()
    if (approved_profile_home is None or home != Path(approved_profile_home).resolve()
            or home.name != 'archimedes'
            or Path(os.environ.get('HERMES_HOME', '')).resolve() != home):
        raise RuntimeDenied('profile_mismatch')
    root = home / 'goals/GOAL_1/deal-desk/runtime-v4'
    manifest_path, grant_path = root / 'deployment.json', root / 'grant.json'
    control_path = root / 'control.sqlite3'
    db_path = home / 'goals/GOAL_1/deal-desk/pipeline.sqlite3'
    for path in (root, manifest_path, grant_path, control_path, db_path):
        if not path.resolve().is_relative_to(home) or path.is_symlink():
            raise RuntimeDenied('production_state_scope')
    if manifest_path.stat().st_size > 16384:
        raise RuntimeDenied('production_manifest_cap')
    manifest = _strict_json(manifest_path.read_text())
    control = ProductionControl(control_path)
    snapshot = control.snapshot()
    if (snapshot['state'] != 'ACTIVE' or snapshot['job_id'] != manifest['job_id']
            or snapshot['expires_at'] != manifest['expires_at']
            or snapshot['max_polls'] != 480 or snapshot['max_model_admissions'] != 8):
        raise RuntimeDenied('production_control_inactive_or_changed')
    if (manifest['version'] != 1 or monitor_script != 'deal_desk_production_v4.py'
            or set(manifest['source_sha256']) != set(SOURCE_FILES)):
        raise RuntimeDenied('production_manifest_invalid')
    for name in SOURCE_FILES:
        if hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() != manifest['source_sha256'][name]:
            raise RuntimeDenied('production_source_changed')
    wrapper = home / 'scripts' / monitor_script
    if hashlib.sha256(wrapper.read_bytes()).hexdigest() != manifest['wrapper_sha256']:
        raise RuntimeDenied('production_wrapper_changed')
    from cron.jobs import get_job
    job = get_job(snapshot['job_id'])
    expected_origin = {'platform': 'local', 'chat_id': manifest['origin_chat_id']}
    origin = job.get('origin') or {} if job else {}
    if (not job or job.get('enabled') is not True or job.get('no_agent') is not False
            or job.get('enabled_toolsets') != [] or job.get('deliver') != 'origin'
            or any(origin.get(key) != value for key, value in expected_origin.items())
            or origin.get('thread_id') or job.get('failure_deliver') not in (None, '', 'origin')
            or job.get('monitor_script') != monitor_script or job.get('monitor_url')
            or job.get('script') or job.get('context_from') or job.get('continuity')
            or job.get('catch_up') is not False
            or job.get('interpreter') != manifest['interpreter']
            or job.get('workdir') != manifest['workdir']
            or job.get('schedule', {}).get('kind') != 'interval'
            or job.get('schedule', {}).get('minutes') != 3
            or job.get('repeat', {}).get('times') != 480):
        raise RuntimeDenied('production_job_contract_mismatch')
    if snapshot.get('v4_wire_payload'):
        expected_hash = hashlib.sha256(snapshot['v4_wire_payload'].encode('utf-8')).hexdigest()
        if (job.get('monitor_state') or {}).get('last_output_hash') != expected_hash:
            raise RuntimeDenied('production_native_hash_binding')
    from .scheduled import current_execution
    execution_id = current_execution(home, snapshot['job_id'])
    if not db_path.is_file():
        raise RuntimeDenied('production_pipeline_missing')

    def load_grant():
        if grant_path.stat().st_size > 16384:
            raise RuntimeDenied('production_grant_cap')
        raw = grant_path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != manifest['grant_sha256']:
            raise RuntimeDenied('production_grant_changed')
        return _strict_json(raw.decode('utf-8'))

    grant = load_grant()
    from . import colony_adapter, gmail_adapter
    from .followup import FollowupQueue
    from .outbound import GmailTransport
    from .runtime import read_cron_receipt
    from .store import DealDeskStore
    store = DealDeskStore(db_path)
    try:
        queue = FollowupQueue(store.connection)
        # Transport construction has no I/O. Its gate rechecks the exact owner
        # lease and immutable grant before each external operation.
        def transport_factory(guard):
            return GmailTransport(profile_home=home, approved_profile_home=approved_profile_home, guard=guard)
        return poll_once(control, store,
            {'colony': colony_adapter.collect, 'gmail': gmail_adapter.collect},
            queue=queue, grant=grant, transport=transport_factory, execution_id=execution_id,
            grant_readback=load_grant, readback=lambda jid, eid: read_cron_receipt(home, jid, eid))
    finally:
        store.close()
