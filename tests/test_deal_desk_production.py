import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
import subprocess
import sys


SCRATCH = Path(os.environ['HERMES_HOME']) / 'cache/scratch'


class ProductionControlTests(unittest.TestCase):
    def test_real_collector_event_preserves_list_and_loop_suppression_headers(self):
        from email.message import EmailMessage
        from tools.deal_desk.gmail_adapter import _event
        from tools.deal_desk.followup import _inbound_failure
        thread = dict(id='unit-thread', channel='gmail', account='sender@example.test',
                      expected_actor='buyer@example.org', external_thread_id='<original@example.test>')
        message = EmailMessage()
        for key, value in [('From', 'buyer@example.org'), ('To', 'sender@example.test'),
                           ('Message-ID', '<reply@example.org>'), ('In-Reply-To', '<original@example.test>'),
                           ('Subject', 'Re: unit pitch'), ('Precedence', 'bulk'),
                           ('List-ID', 'unit.example.org'), ('List-Unsubscribe', '<mailto:list@example.org>'),
                           ('X-Auto-Response-Suppress', 'All')]:
            message[key] = value
        event = _event(message, uid=42, mailbox='INBOX', thread=thread, parent_id='<original@example.test>',
                       kind='reply_candidate', body='UNIT TEST ONLY', flags='', observed_at='unit-time')
        self.assertEqual('bulk', event['evidence'].get('precedence'))
        self.assertEqual('unit.example.org', event['evidence'].get('list_id'))
        self.assertTrue(event['evidence'].get('list_unsubscribe'))
        self.assertEqual('All', event['evidence'].get('x_auto_response_suppress'))
        self.assertEqual('automated_or_list', _inbound_failure(event, thread))

    def test_signal_requires_a_poll_and_persists_pause_when_model_budget_exhausts(self):
        from tools.deal_desk import production
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            control = production.ProductionControl(Path(tmp) / 'control.sqlite3', clock=lambda: 1000)
            control.initialize(job_id='v4-test', expires_at=2000, max_polls=10, max_model_admissions=1)
            control.transition('ACTIVE')
            token = control.claim('native:e1', lease_seconds=150)
            with self.assertRaises(production.RuntimeDenied):
                control.signal(token, [], source_codes=[], action_state=[], execution_id='e1')
            control.admit_poll(token)
            control.signal(token, [], source_codes=[], action_state=[], execution_id='e1')
            with control._locked() as data:
                data['v4_pending'] = None  # Isolate admission semantics, no native effect.
            control.admit_poll(token)
            with self.assertRaises(production.RuntimeDenied):
                control.signal(token, [], source_codes=['source_error'], action_state=[], execution_id='e2')
            self.assertEqual('PAUSED', control.snapshot()['state'])
            self.assertEqual(1, control.snapshot()['model_admissions'])

    def test_installed_wrapper_rejects_same_basename_profile_without_output(self):
        script = Path(os.environ['HERMES_HOME']) / 'scripts/deal_desk_production_v4.py'
        self.assertTrue(script.is_file())
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            env = dict(os.environ, HERMES_HOME=str(Path(tmp) / 'archimedes'))
            for args in ([], ['--worker'], ['--stop']):
                result = subprocess.run([sys.executable, str(script), *args], env=env, cwd=tmp,
                                        capture_output=True, text=True, timeout=5)
                self.assertEqual(2, result.returncode)
                self.assertEqual('', result.stdout)
                self.assertIn('profile_or_interpreter_rejected', result.stderr)

    def test_entrypoint_rejects_untrusted_profile_before_loading_any_state(self):
        from tools.deal_desk import production
        self.assertTrue(callable(getattr(production, 'main', None)))
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            fake_home = Path(tmp) / 'archimedes'
            with self.assertRaisesRegex(production.RuntimeDenied, 'profile_mismatch'):
                production.main(profile_home=fake_home, approved_profile_home=Path(os.environ['HERMES_HOME']),
                                monitor_script='deal_desk_production_v4.py')
        with self.assertRaisesRegex(production.RuntimeDenied, 'profile_mismatch'):
            production.main(profile_home=Path(os.environ['HERMES_HOME']), approved_profile_home=None,
                            monitor_script='deal_desk_production_v4.py')

    def test_invalid_persisted_result_retries_once_without_losing_pending_batch(self):
        from tools.deal_desk import production
        self.assertTrue(callable(getattr(production.ProductionControl, 'retry_pending', None)))
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            control = production.ProductionControl(Path(tmp) / 'control.sqlite3', clock=lambda: 1000)
            control.initialize(job_id='v4-test', expires_at=2000, max_polls=10, max_model_admissions=3)
            control.transition('ACTIVE')
            token = control.claim('native:e1', lease_seconds=150)
            control.admit_poll(token)
            control.signal(token, [], source_codes=[], action_state=[], execution_id='e1')
            batch = control.snapshot()['v4_pending']
            control.release(token)
            receipt = make_receipt(batch, [])
            receipt['saved']['result']['final_response'] = 'invalid unit-test response'
            receipt['saved']['result']['cron_result'][2] = 'invalid unit-test response'
            token = control.claim('native:e2', lease_seconds=150)
            control.admit_poll(token)
            self.assertTrue(control.retry_pending(token, execution_id='e2', readback=lambda j, e: receipt))
            retried = control.snapshot()['v4_pending']
            self.assertEqual(batch['nonce'], retried['nonce'])
            self.assertEqual(2, retried['generation'])
            self.assertEqual(2, control.snapshot()['model_admissions'])
            receipt = make_receipt(retried, [])
            receipt['saved']['result']['final_response'] = '{}'
            receipt['saved']['result']['cron_result'][2] = '{}'
            with self.assertRaises(production.RuntimeDenied):
                control.retry_pending(token, execution_id='e3', readback=lambda j, e: receipt)
            self.assertEqual('PAUSED', control.snapshot()['state'])
            self.assertEqual(retried, control.snapshot()['v4_pending'])

    def test_native_poll_persists_sources_then_suppresses_unchanged_context(self):
        from tools.deal_desk import production
        from tools.deal_desk.followup import FollowupQueue
        from tools.deal_desk.store import DealDeskStore
        self.assertTrue(callable(getattr(production, 'poll_once', None)))
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            control = production.ProductionControl(Path(tmp) / 'control.sqlite3', clock=lambda: 1000)
            control.initialize(job_id='v4-test', expires_at=2000, max_polls=10, max_model_admissions=3)
            control.transition('ACTIVE')
            store = DealDeskStore(Path(tmp) / 'pipeline.sqlite3')
            try:
                store.initialize()
                store.upsert_opportunity({'id': 'op1', 'buyer': 'Synthetic unit test'})
                store.upsert_thread({'id': 't1', 'opportunity_id': 'op1', 'channel': 'colony',
                    'account': 'synthetic', 'external_thread_id': 'synthetic-post', 'monitor_enabled': True})
                queue = FollowupQueue(store.connection, clock=lambda: 1000)
                queue.initialize()
                calls = []
                factories = []
                def transport_factory(guard):
                    self.assertTrue(guard())
                    factories.append(1)
                    return object()  # Empty queue must never call a send method.
                def collect(threads, cursors):
                    calls.append(1)
                    return dict(events=[], cursors={}, errors=[], observations=[dict(
                        thread_id='t1', checked_at=f'unit-check-{len(calls)}', complete=True)])
                first = production.poll_once(control, store, {'colony': collect}, queue=queue,
                    grant={}, transport=transport_factory, execution_id='e1', readback=lambda jid, eid: None)
                receipt = make_receipt(control.snapshot()['v4_pending'], [])
                second = production.poll_once(control, store, {'colony': collect}, queue=queue,
                    grant={}, transport=transport_factory, execution_id='e2', readback=lambda jid, eid: receipt)
                self.assertEqual(first, second)
                self.assertEqual(0, len(factories))  # Construct only for a selected ready buyer.
                self.assertEqual(2, len(store.list_observations()))
                self.assertEqual(1, control.snapshot()['model_admissions'])
                self.assertIsNotNone(control.snapshot()['v4_last_result'])
                control.transition('STOPPED')
                with self.assertRaises(production.RuntimeDenied):
                    production.poll_once(control, store, {'colony': collect}, queue=queue,
                        grant={}, transport=None, execution_id='e3', readback=lambda jid, eid: receipt)
                self.assertEqual(2, len(calls))
            finally:
                store.close()

    def test_verified_disposition_archives_business_work_before_event_ack(self):
        from tools.deal_desk import production
        from tools.deal_desk.followup import FollowupQueue
        from tools.deal_desk.store import DealDeskStore
        self.assertTrue(callable(getattr(production, 'reconcile_pending', None)))
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            control = production.ProductionControl(Path(tmp) / 'control.sqlite3', clock=lambda: 1000)
            control.initialize(job_id='v4-test', expires_at=2000, max_polls=10, max_model_admissions=3)
            control.transition('ACTIVE')
            store = DealDeskStore(Path(tmp) / 'pipeline.sqlite3')
            try:
                store.initialize()
                store.upsert_opportunity({'id': 'op1', 'buyer': 'Synthetic unit test'})
                store.upsert_thread({'id': 't1', 'opportunity_id': 'op1', 'channel': 'colony',
                                     'account': 'synthetic', 'external_thread_id': 'synthetic-post',
                                     'monitor_enabled': True})
                store.apply_collection({'events': [dict(event_id='unit-e1', channel='colony',
                    external_event_id='unit-e1', thread_id='t1', body='UNIT TEST ONLY',
                    kind='reply_candidate', correlation_status='ambiguous', observed_at='unit-time')]})
                queue = FollowupQueue(store.connection, clock=lambda: 1000)
                queue.initialize()
                token = control.claim('native:e1', lease_seconds=150)
                control.admit_poll(token)
                control.signal(token, store.pending_events(), source_codes=[], action_state=[], execution_id='e1')
                batch = control.snapshot()['v4_pending']
                self.assertFalse(production.reconcile_pending(control, token, store, queue,
                                 grant={}, readback=lambda jid, eid: None))
                self.assertEqual(1, len(store.pending_events()))
                receipt = make_receipt(batch, [dict(event_id='unit-e1', action='review_only',
                                                    draft='Draft remains available.', reason='Identity unresolved.')])
                self.assertTrue(production.reconcile_pending(control, token, store, queue,
                                grant={}, readback=lambda jid, eid: receipt))
                self.assertEqual([], store.pending_events())
                self.assertEqual('Draft remains available.', queue.review_queue()[0]['draft'])
                self.assertEqual('review_only', queue.review_queue()[0]['status'])
                self.assertIsNone(control.snapshot()['v4_pending'])
                control.release(token)
            finally:
                store.close()

    def test_disposition_requires_actual_bound_native_success_not_model_assertion(self):
        from tools.deal_desk import production
        self.assertTrue(callable(getattr(production, 'verify_disposition', None)))
        batch = dict(nonce='nonce', digest=production.event_digest([]), event_ids=[],
                     generation=1, job_id='v4-test', execution_id='e1', created_at=1000)
        response = json.dumps({'type': 'deal_desk_v4',
                               'batch': {k: v for k, v in batch.items() if k != 'created_at'},
                               'decisions': [], 'summary_vi': 'Nguồn Gmail chưa đủ bao phủ DSN.'})
        receipt = {'execution': {'id': 'e1', 'job_id': 'v4-test', 'status': 'completed',
                                 'error': None, 'claimed_at': 'claimed',
                                 'finished_at': '2026-12-04T16:00:00+00:00'},
                   'admission': {'request_id': 'cron:v4-test:e1', 'principal_id': 'cron-owner',
                                 'status': 'terminal', 'outcome': 'completed',
                                 'admission_id': 'a1', 'target_session_id': 's1'},
                   'saved': {'result': {'completed': True, 'failed': False,
                                        'final_response': response,
                                        'cron_result': [True, 'unit-test-only.txt', response, None]}}}
        result = production.verify_disposition(batch, receipt)
        self.assertIsNotNone(result)
        self.assertEqual('a1', result['proof']['admission_id'])
        receipt['admission']['principal_id'] = 'wrong-owner'
        self.assertIsNone(production.verify_disposition(batch, receipt))
        self.assertIsNone(production.verify_disposition(batch, None))

    def test_unchanged_pending_signal_reserves_only_one_model_admission(self):
        self.assertIsNotNone(importlib.util.find_spec('tools.deal_desk.production'))
        from tools.deal_desk.production import ProductionControl
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            control = ProductionControl(Path(tmp) / 'control.sqlite3', clock=lambda: 1000)
            control.initialize(job_id='v4-test', expires_at=2000, max_polls=10,
                               max_model_admissions=3)
            control.transition('ACTIVE')
            token = control.claim('native:e1', lease_seconds=150)
            control.admit_poll(token)
            first = control.signal(token, [], source_codes=['source_incomplete:gmail'],
                                   action_state=[], execution_id='e1')
            control.release(token)
            token = control.claim('native:e2', lease_seconds=150)
            control.admit_poll(token)
            second = control.signal(token, [], source_codes=['source_incomplete:gmail'],
                                    action_state=[], execution_id='e2')
            control.release(token)
            self.assertEqual(first, second)
            self.assertEqual(1, control.snapshot()['model_admissions'])
            self.assertEqual('e1', json.loads(first)['batch']['execution_id'])


class InstalledProductionFenceTests(unittest.TestCase):
    def test_explicit_stop_cleans_native_schedule_without_rewriting_terminal_state(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        from types import ModuleType
        from unittest.mock import patch
        from tools.deal_desk.production import ProductionControl
        script = Path(os.environ['HERMES_HOME']) / 'scripts/deal_desk_production_v4.py'
        spec = importlib.util.spec_from_file_location('offline_installed_v4_stop', script)
        assert spec is not None and spec.loader is not None
        wrapper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wrapper)
        for initial in ('ACTIVE', 'STOPPED', 'EXPIRED'):
            with self.subTest(initial=initial), tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
                home = Path(tmp) / 'archimedes'
                root = home / 'goals/GOAL_1/deal-desk/runtime-v4'
                root.mkdir(parents=True)
                (home / 'cache/scratch').mkdir(parents=True)
                (root / 'deployment.json').write_text(json.dumps({'job_id': 'owned-offline'}))
                now = [1000]
                control = ProductionControl(root / 'control.sqlite3', clock=lambda: now[0])
                control.initialize(job_id='owned-offline', expires_at=2000,
                                   max_polls=10, max_model_admissions=8)
                control.transition('ACTIVE')
                if initial == 'STOPPED':
                    control.transition('STOPPED')
                elif initial == 'EXPIRED':
                    now[0] = 2001  # Expiry is first observed inside the stop operation.
                expected = 'EXPIRED' if initial == 'EXPIRED' else 'STOPPED'
                due = '2026-12-04T23:39:11+07:00'
                job = dict(id='owned-offline', enabled=True, state='scheduled',
                           monitor_script=wrapper.MONITOR, next_run_at=due,
                           pending_slot={'at': due}, fire_claim={'by': 'already-running'})
                calls = []
                native = ModuleType('cron.jobs')
                def get_job(job_id):
                    self.assertEqual('owned-offline', job_id)
                    self.assertEqual(expected, control.snapshot()['state'])
                    calls.append('get')
                    return dict(job)
                def pause_job(job_id, reason):
                    self.assertEqual('owned-offline', job_id)
                    self.assertEqual(expected, control.snapshot()['state'])
                    calls.append('pause')
                    job.update(enabled=False, state='paused')
                    job.pop('pending_slot', None)
                    return dict(job)
                setattr(native, 'get_job', get_job)
                setattr(native, 'pause_job', pause_job)
                stdout, stderr = StringIO(), StringIO()
                with patch.object(wrapper, 'APPROVED_HOME', home), \
                        patch.dict(os.environ, {'HERMES_HOME': str(home)}), \
                        patch.object(sys, 'argv', [str(script), '--stop']), \
                        patch.object(sys, 'path', list(sys.path)), \
                        patch('tools.deal_desk.production.ProductionControl', return_value=control), \
                        patch.dict(sys.modules, {'cron': ModuleType('cron'), 'cron.jobs': native}), \
                        redirect_stdout(stdout), redirect_stderr(stderr):
                    code = wrapper.main()
                self.assertEqual(0, code, stderr.getvalue())
                self.assertEqual('', stderr.getvalue())
                self.assertEqual(dict(job_id='owned-offline', control_state=expected,
                                      enabled=False, next_run_at=due), json.loads(stdout.getvalue()))
                self.assertEqual(expected, control.snapshot()['state'])
                self.assertEqual(['get', 'pause', 'get'], calls)
                self.assertNotIn('pending_slot', job)
                self.assertEqual({'by': 'already-running'}, job['fire_claim'])

    def test_native_pause_verifies_exact_owned_job_and_cleared_pending_slot(self):
        from types import ModuleType
        from unittest.mock import patch
        from tools.deal_desk.production import ProductionControl
        script = Path(os.environ['HERMES_HOME']) / 'scripts/deal_desk_production_v4.py'
        spec = importlib.util.spec_from_file_location('offline_installed_v4_validation', script)
        wrapper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wrapper)
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            home = Path(tmp) / 'archimedes'
            root = home / 'goals/GOAL_1/deal-desk/runtime-v4'
            root.mkdir(parents=True)
            (root / 'deployment.json').write_text(json.dumps({'job_id': 'owned-offline'}))
            control = ProductionControl(root / 'control.sqlite3')
            control.initialize(job_id='owned-offline', expires_at=__import__('time').time() + 2000,
                               max_polls=10, max_model_admissions=8)
            control.transition('STOPPED')
            for defect in ('wrong-id-before', 'wrong-id-after', 'enabled', 'state', 'pending-slot'):
                with self.subTest(defect=defect):
                    before = dict(id='owned-offline', monitor_script=wrapper.MONITOR, enabled=True,
                                  state='scheduled', next_run_at=None)
                    after = dict(before, enabled=False, state='paused')
                    if defect == 'wrong-id-before':
                        before['id'] = 'some-other-job'
                    if defect == 'wrong-id-after':
                        after['id'] = 'some-other-job'
                    if defect == 'enabled':
                        after['enabled'] = True
                    if defect == 'state':
                        after['state'] = 'scheduled'
                    if defect == 'pending-slot':
                        after['pending_slot'] = {'at': 'still-queued'}
                    native = ModuleType('cron.jobs')
                    readbacks = iter([before, after])
                    pauses = []
                    native.get_job = lambda job_id: next(readbacks)
                    native.pause_job = lambda job_id, reason: pauses.append(job_id)
                    with patch.object(wrapper, 'APPROVED_HOME', home), patch.dict(sys.modules,
                            {'cron': ModuleType('cron'), 'cron.jobs': native}):
                        with self.assertRaises(RuntimeError):
                            wrapper.fence_native()
                    self.assertEqual([] if defect == 'wrong-id-before' else ['owned-offline'], pauses)

    def test_native_pause_retains_schedule_and_does_not_claim_active_execution_cancellation(self):
        from types import ModuleType
        from unittest.mock import patch
        from tools.deal_desk.production import ProductionControl
        script = Path(os.environ['HERMES_HOME']) / 'scripts/deal_desk_production_v4.py'
        spec = importlib.util.spec_from_file_location('offline_installed_v4', script)
        wrapper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wrapper)
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            home = Path(tmp) / 'archimedes'
            root = home / 'goals/GOAL_1/deal-desk/runtime-v4'
            root.mkdir(parents=True)
            (root / 'deployment.json').write_text(json.dumps({'job_id': 'owned-offline'}))
            control = ProductionControl(root / 'control.sqlite3')
            control.initialize(job_id='owned-offline', expires_at=__import__('time').time() + 2000,
                               max_polls=10, max_model_admissions=8)
            control.transition('ACTIVE')
            due = '2026-12-04T23:39:11+07:00'
            job = dict(id='owned-offline', enabled=True, state='scheduled', monitor_script=wrapper.MONITOR,
                       next_run_at=due, pending_slot={'at': due}, fire_claim={'by': 'already-running'})
            calls = []
            native = ModuleType('cron.jobs')
            def get_job(job_id):
                self.assertEqual('owned-offline', job_id)
                calls.append(('get', control.snapshot()['state']))
                return dict(job)
            def pause_job(job_id, reason):
                self.assertEqual('owned-offline', job_id)
                self.assertEqual('STOPPED', control.snapshot()['state'])
                calls.append(('pause', job_id))
                # Native pause_job/update_job semantics, not a scheduler invocation.
                job.update(enabled=False, state='paused')
                job.pop('pending_slot', None)
                return dict(job)
            native.get_job, native.pause_job = get_job, pause_job
            with patch.object(wrapper, 'APPROVED_HOME', home), patch.dict(sys.modules,
                    {'cron': ModuleType('cron'), 'cron.jobs': native}):
                try:
                    result = wrapper.fence_native(stop=True)
                except RuntimeError as exc:
                    self.fail(f'Native disabled/paused job with retained schedule was rejected: {exc}')
            self.assertEqual(dict(job_id='owned-offline', control_state='STOPPED', enabled=False,
                                  next_run_at=due), result)
            self.assertEqual([('get', 'STOPPED'), ('pause', 'owned-offline'), ('get', 'STOPPED')], calls)
            self.assertEqual({'by': 'already-running'}, job['fire_claim'])
            self.assertNotIn('pending_slot', job)
            self.assertEqual(due, job['next_run_at'])


class ProductionSendFenceTests(unittest.TestCase):
    def setUp(self):
        from tools.deal_desk.production import ProductionControl
        from tools.deal_desk.store import DealDeskStore
        from tools.deal_desk.followup import FollowupQueue
        self.temp = tempfile.TemporaryDirectory(dir=SCRATCH)
        self.addCleanup(self.temp.cleanup)
        self.control = ProductionControl(Path(self.temp.name) / 'control.sqlite3', clock=lambda: 1000)
        self.control.initialize(job_id='offline-v4', expires_at=2000, max_polls=10, max_model_admissions=8)
        self.control.transition('ACTIVE')
        self.store = DealDeskStore(Path(self.temp.name) / 'pipeline.sqlite3')
        self.addCleanup(self.store.close)
        self.store.initialize()
        self.queue = FollowupQueue(self.store.connection, clock=lambda: 1000)
        self.queue.initialize()
        self.grant = dict(version=1, id='offline-grant', state='ACTIVE', expires_at=2000,
                          max_total_attempts=5, max_attempts_per_buyer=1, allowed_threads={})
        self.sent = []

    def ready(self, suffix):
        from tools.deal_desk.gmail_adapter import ACCOUNT, _event
        from email.message import EmailMessage
        thread = dict(id='thread-' + suffix, opportunity_id='opp-' + suffix, channel='gmail',
                      account=ACCOUNT, expected_actor=suffix + '@example.org', monitor_enabled=True,
                      external_thread_id='<original-' + suffix + '@example.test>',
                      metadata={'subject': 'Original pitch'})
        self.store.upsert_opportunity(dict(id=thread['opportunity_id'], buyer='OFFLINE TEST ONLY'))
        self.store.upsert_thread(thread)
        self.grant['allowed_threads'][thread['id']] = dict(opportunity_id=thread['opportunity_id'],
            account=ACCOUNT, recipient=thread['expected_actor'], external_thread_id=thread['external_thread_id'],
            subject='Original pitch', expires_at=1900)
        message = EmailMessage()
        for key, value in [('From', thread['expected_actor']), ('To', ACCOUNT),
                           ('Subject', 'Re: Original pitch'), ('Message-ID', '<reply-' + suffix + '@example.org>'),
                           ('In-Reply-To', thread['external_thread_id']),
                           ('Authentication-Results', 'mx.google.com; dmarc=pass header.from=example.org')]:
            message[key] = value
        event = _event(message, uid=42, mailbox='INBOX', thread=thread,
            parent_id=thread['external_thread_id'], kind='reply_candidate', body='Please clarify scope.',
            flags='', observed_at='offline-time')
        self.store.apply_collection({'events': [event]})
        return event, thread

    def enqueue(self, pairs):
        self.queue.apply_disposition(events=[e for e, t in pairs], threads=self.store.list_threads(),
            decisions=[dict(event_id=e['event_id'], action='request_scope', draft='Business draft stays open.',
                            reason='Offline verified disposition fixture') for e, t in pairs],
            grant=self.grant, guard=lambda: True)

    def poll(self, collect, execution_id='offline-1', transport=None):
        from tools.deal_desk.production import poll_once
        sent = self.sent
        class Transport:
            def send(self, intent):
                sent.append(intent)
                return {'accepted': True}
            def verify(self, intent):
                return {'verified': True}
        return poll_once(self.control, self.store, {'gmail': collect}, queue=self.queue,
                         grant=self.grant, transport=transport or Transport(), execution_id=execution_id,
                         readback=lambda jid, eid: None)

    @staticmethod
    def complete(threads, cursors):
        return dict(events=[], cursors={}, errors=[], observations=[dict(thread_id=t['id'],
            checked_at='offline-now', complete=True) for t in threads])

    def test_current_selected_thread_connection_failure_defers_only_affected_buyer(self):
        from tools.deal_desk import gmail_adapter
        from test_deal_desk_gmail import FakeIMAP, _plain_message
        failed, one = self.ready('a-failed')
        healthy, two = self.ready('z-healthy')
        self.enqueue([(failed, one), (healthy, two)])
        original = _plain_message(two['external_thread_id'], sender=two['account'],
                                  recipient=two['expected_actor'], subject='Original pitch')
        fake = FakeIMAP({'[Gmail]/Sent Mail': {1: original}, 'INBOX': {}, '[Gmail]/All Mail': {}})
        connections = iter([None, fake])
        collected = []
        def collect(threads, cursors):
            result = gmail_adapter.collect(threads, cursors, conn_factory=lambda **kw: next(connections))
            collected.append(result)
            return result
        self.poll(collect)
        self.assertEqual(['imap_connect_failed', 'dsn_embedded_linkage_unknown'], collected[0]['errors'])
        self.assertEqual([two['id']], [intent['thread_id'] for intent in self.sent])
        rows = {row['event_id']: row for row in self.queue.review_queue()}
        self.assertEqual('ready', rows[failed['event_id']]['status'])
        self.assertIsNone(rows[failed['event_id']]['attempted_at'])
        self.assertEqual('Business draft stays open.', rows[failed['event_id']]['draft'])
        self.assertEqual('verified', rows[healthy['event_id']]['status'])
        self.poll(lambda threads, cursors: dict(events=[], cursors={}, errors=['imap_connect_failed'],
            observations=[dict(thread_id=one['id'], checked_at='offline-later', complete=False,
                               errors=['imap_connect_failed'])]), execution_id='offline-2')
        self.assertEqual(1, len(self.sent))
        self.assertIsNone(self.queue.review_queue()[0]['attempted_at'])

    def test_source_level_channel_failure_does_not_fence_complete_other_channel(self):
        from tools.deal_desk.production import poll_once
        event, thread = self.ready('healthy')
        self.enqueue([(event, thread)])
        self.store.upsert_opportunity(dict(id='offline-colony', buyer='OFFLINE ONLY'))
        self.store.upsert_thread(dict(id='colony-unavailable', opportunity_id='offline-colony', channel='colony',
            account='offline', external_thread_id='offline-post', monitor_enabled=True))
        sent = self.sent
        class Transport:
            def send(self, intent):
                sent.append(intent)
                return {'accepted': True}
            def verify(self, intent):
                return {'verified': True}
        # Dispatcher emits adapter_missing:colony without an observation.
        poll_once(self.control, self.store, {'gmail': self.complete}, queue=self.queue,
                  grant=self.grant, transport=Transport(), execution_id='offline-1', readback=lambda j, e: None)
        self.assertEqual([thread['id']], [intent['thread_id'] for intent in self.sent])

    def test_archived_subject_stop_does_not_demote_or_block_unrelated_ready_buyer(self):
        import copy
        blocked, one = self.ready('a-blocked')
        healthy, two = self.ready('z-healthy')
        self.enqueue([(blocked, one), (healthy, two)])
        stop = copy.deepcopy(blocked)
        stop.update(event_id='archived-stop', external_event_id='<stop@example.org>', body='Thank you.')
        stop['evidence']['subject'] = 'Do not contact me'
        self.store.apply_collection({'events': [stop]})
        self.store.ack_event(stop['event_id'], 'previous-triage')
        self.poll(self.complete)
        self.assertEqual([two['id']], [intent['thread_id'] for intent in self.sent])
        self.poll(self.complete, execution_id='offline-2')
        self.assertEqual(1, len(self.sent), 'Later polls cannot send after the known archived stop')
        row = {r['event_id']: r for r in self.queue.review_queue()}[blocked['event_id']]
        self.assertEqual(('ready', None, '', 'Business draft stays open.'),
                         (row['status'], row['attempted_at'], row['failure_reason'], row['draft']))

    def test_unknown_source_errors_fail_closed_even_with_complete_observations(self):
        event, thread = self.ready('healthy')
        self.enqueue([(event, thread)])
        errors = ['imap_connect_failed', 'adapter_failed:unknown',
                  'dsn_embedded_linkage_unknown', 'network_read_incomplete']
        for index, error in enumerate(errors):
            with self.subTest(error=error):
                def collect(threads, cursors):
                    result = self.complete(threads, cursors)
                    result['errors'] = [error]
                    return result
                self.poll(collect, execution_id='offline-' + str(index))
                self.assertEqual([], self.sent)
                self.assertEqual('ready', self.queue.review_queue()[0]['status'])
                self.assertIsNone(self.queue.review_queue()[0]['attempted_at'])

    def test_extra_unattributable_error_is_not_hidden_by_same_thread_error_code(self):
        failed, one = self.ready('a-failed')
        healthy, two = self.ready('z-healthy')
        self.enqueue([(failed, one), (healthy, two)])
        def collect(threads, cursors):
            result = self.complete(threads, cursors)
            result['errors'] = ['imap_connect_failed', 'imap_connect_failed']
            result['observations'][0].update(complete=False, errors=['imap_connect_failed'])
            return result
        self.poll(collect)
        self.assertEqual([], self.sent)
        self.assertTrue(all(row['status'] == 'ready' and row['attempted_at'] is None
                            for row in self.queue.review_queue()))

    def test_arbitrary_incomplete_records_are_not_treated_as_dsn_coverage_only(self):
        import copy
        event, thread = self.ready('healthy')
        self.enqueue([(event, thread)])
        known = dict(thread_id=thread['id'], checked_at='offline-now', complete=False,
            errors=['dsn_embedded_linkage_unknown'],
            flags=dict(reply_header_search_complete=True, original_exact_message_found=True),
            scope=dict(dsn_search='exact_top_level_relation_headers_only', dsn_embedded_linkage='unknown'),
            pagination=dict(truncated=False))
        records = [dict(thread_id=thread['id'], checked_at='offline-now', complete=False, errors=[])]
        for key, value in [('flags', {}), ('scope', {}), ('pagination', {'truncated': True}),
                           ('errors', ['dsn_embedded_linkage_unknown', 'imap_fetch_failed'])]:
            record = copy.deepcopy(known)
            record[key] = value
            records.append(record)
        records.append(dict(thread_id=thread['id'], checked_at='offline-now', complete=True,
                            errors=['imap_search_failed']))
        records.append(None)  # Missing current observation also defers, despite older queue evidence.
        for index, observation in enumerate(records):
            with self.subTest(observation=observation):
                self.poll(lambda threads, cursors: dict(events=[], cursors={},
                    observations=[observation] if observation else [],
                    errors=observation.get('errors', []) if observation else []),
                    execution_id='offline-' + str(index))
                self.assertEqual([], self.sent)
                self.assertEqual('ready', self.queue.review_queue()[0]['status'])
                self.assertIsNone(self.queue.review_queue()[0]['attempted_at'])

    def test_selected_factory_rechecks_new_subject_stop_at_transport_last_mile(self):
        import copy
        event, thread = self.ready('healthy')
        self.enqueue([(event, thread)])
        selected = []
        sent = self.sent
        store = self.store
        def factory(guard):
            self.assertTrue(guard())
            selected.append(1)
            class Transport:
                def send(self, intent):
                    # Stop becomes known after reservation/factory binding but
                    # before the actual fake transport operation.
                    stop = copy.deepcopy(event)
                    stop.update(event_id='last-mile-stop', body='Thank you.')
                    stop['evidence']['subject'] = 'Stop emailing me'
                    store.apply_collection({'events': [stop]})
                    if guard() is not True:
                        raise RuntimeError('last_mile_denied')
                    sent.append(intent)
                    return {'accepted': True}
                def verify(self, intent):
                    raise AssertionError('No verify after denied send')
            return Transport()
        self.poll(self.complete, transport=factory)
        self.assertEqual([1], selected)
        self.assertEqual([], self.sent)
        row = self.queue.review_queue()[0]
        self.assertEqual('reconcile', row['status'])
        self.assertIsNotNone(row['attempted_at'])  # Reserved attempt is conservatively consumed.
        self.poll(self.complete, execution_id='offline-2')
        self.assertEqual([], self.sent)
        self.assertEqual([1], selected)

    def _assert_real_transport_stop_during_login(self, use_factory):
        import copy
        from tools.deal_desk.outbound import GmailTransport
        from test_deal_desk_outbound import Adapter, SMTP
        event, thread = self.ready('healthy')
        self.enqueue([(event, thread)])
        store = self.store
        class StopOnLogin(SMTP):
            def login(self, account, password):
                result = super().login(account, password)
                stop = copy.deepcopy(event)
                stop.update(event_id='known-stop-after-login', body='Thank you.')
                stop['evidence']['subject'] = 'Do not contact me'
                store.apply_collection({'events': [stop]})
                return result
        smtp = StopOnLogin()
        home = Path(os.environ['HERMES_HOME'])
        factories = []
        def factory(guard):
            factories.append(guard())
            return GmailTransport(profile_home=home, approved_profile_home=home, guard=guard,
                                  adapter_factory=Adapter, smtp_factory=lambda **kw: smtp,
                                  conn_factory=lambda **kw: self.fail('No IMAP operation after known stop'))
        transport = factory if use_factory else factory(lambda: True)
        self.poll(self.complete, transport=transport)
        self.assertEqual([True], factories)
        self.assertTrue(any(call[0] == 'login' for call in smtp.calls))
        self.assertFalse(any(call[0] == 'send_message' for call in smtp.calls), smtp.calls)
        row = self.queue.review_queue()[0]
        self.assertEqual('reconcile', row['status'])
        self.assertEqual('guard_rejected', row['receipt']['send']['error'])
        self.assertIs(row['receipt']['send']['attempted'], False)
        self.poll(self.complete, execution_id='offline-2', transport=transport)
        self.assertEqual([True], factories)
        self.assertFalse(any(call[0] == 'send_message' for call in smtp.calls))

    def test_real_selected_transport_fences_subject_stop_after_smtp_login(self):
        self._assert_real_transport_stop_during_login(use_factory=True)

    def test_real_legacy_transport_gets_selected_subject_stop_guard(self):
        self._assert_real_transport_stop_during_login(use_factory=False)

    def test_archived_subject_only_opt_out_fences_older_ready_reply(self):
        import copy
        event, thread = self.ready('blocked')
        self.enqueue([(event, thread)])
        stop = copy.deepcopy(event)
        stop.update(event_id='archived-stop', external_event_id='<stop@example.org>', body='Thank you.')
        stop['evidence']['subject'] = 'Please stop emailing me'
        self.store.apply_collection({'events': [stop]})
        self.store.ack_event(stop['event_id'], 'previous-triage')
        self.poll(self.complete)
        self.assertEqual([], self.sent, 'An archived subject opt-out must fence an older ready reply')
        row = self.queue.review_queue()[0]
        self.assertEqual('ready', row['status'])
        self.assertIsNone(row['attempted_at'])
        self.assertEqual('Business draft stays open.', row['draft'])


def make_receipt(batch, decisions):
    response = json.dumps({'type': 'deal_desk_v4',
        'batch': {k: batch[k] for k in ('nonce', 'digest', 'event_ids', 'generation', 'job_id', 'execution_id')},
        'decisions': decisions, 'summary_vi': 'UNIT TEST ONLY'})
    return {'execution': {'id': batch['execution_id'], 'job_id': batch['job_id'], 'status': 'completed',
                         'error': None, 'claimed_at': 'claimed', 'finished_at': '2026-12-04T16:00:00+00:00'},
            'admission': {'request_id': f"cron:{batch['job_id']}:{batch['execution_id']}",
                          'principal_id': 'cron-owner', 'status': 'terminal', 'outcome': 'completed',
                          'admission_id': 'a1', 'target_session_id': 's1'},
            'saved': {'result': {'completed': True, 'failed': False, 'final_response': response,
                                 'cron_result': [True, 'unit-test-only.txt', response, None]}}}


if __name__ == '__main__':
    unittest.main()
