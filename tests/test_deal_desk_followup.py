"""Offline V4 tests: all databases are disposable profile-scratch fixtures."""
from __future__ import annotations
import os

from contextlib import closing
import copy
import importlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.deal_desk.store import DealDeskStore

SCRATCH = Path(os.environ['HERMES_HOME']) / 'cache/scratch'


class RecordingTransport:
    def __init__(self):
        self.sent = []
        self.verified = []

    def send(self, intent):
        self.sent.append(copy.deepcopy(intent))
        return {'accepted': True}

    def verify(self, intent):
        self.verified.append(copy.deepcopy(intent))
        return {'verified': True}


class FollowupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='deal-desk-followup-', dir=SCRATCH)
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'pipeline.sqlite3'
        self.store = DealDeskStore(self.path)
        self.addCleanup(self.store.close)
        self.store.initialize()
        self.now = 1000.0

    def queue(self):
        try:
            module = importlib.import_module('tools.deal_desk.followup')
        except ModuleNotFoundError as exc:
            if exc.name != 'tools.deal_desk.followup':
                raise
            self.fail('FollowupQueue implementation is missing')
        return module.FollowupQueue(self.store.connection, clock=lambda: self.now)

    def seed(self, suffix='one', recipient='buyer@example.org'):
        account = 'sender@example.test'
        thread = {'id': 'thread:' + suffix, 'opportunity_id': 'opp:' + suffix,
                  'channel': 'gmail', 'account': account,
                  'external_thread_id': '<original-' + suffix + '@example.test>',
                  'expected_actor': recipient, 'monitor_enabled': True,
                  'metadata': {'subject': 'Original pitch'}}
        self.store.upsert_opportunity({'id': thread['opportunity_id'], 'buyer': recipient,
                                       'stage': 'contacted'})
        self.store.upsert_thread(thread)
        native_id = '<reply-' + suffix + '@example.org>'
        event = {'event_id': 'gmail:' + account + ':' + native_id, 'channel': 'gmail',
                 'external_event_id': native_id, 'thread_id': thread['id'],
                 'actor_id': recipient, 'in_reply_to': thread['external_thread_id'],
                 'body': 'Can you explain the proposed work?', 'kind': 'reply_candidate',
                 'correlation_status': 'matched', 'observed_at': 'fixture-time',
                 'evidence': {'from': [recipient], 'to': [account], 'cc': [],
                              'subject': 'Re: Original pitch',
                              'authentication_results': ['mx.google.com; dmarc=pass header.from=example.org'],
                              'authentication_assurance': 'reported_header_unverified',
                              'actor_match_is_identity_or_assent': False,
                              'suppression_headers': {'auto_submitted': [], 'precedence': [],
                                  'list_id': [], 'list_unsubscribe': [], 'x_auto_response_suppress': []},
                              'auto_submitted': None, 'flags': '(\\Seen)', 'uid': 42,
                              'mailbox': 'INBOX', 'read_only': True, 'body_peek': True,
                              'parent_message_id': thread['external_thread_id'],
                              'message_id_exact': native_id, 'dsn': None}}
        self.store.apply_collection({'events': [event]})
        return event, thread

    def grant(self, threads):
        return {'version': 1, 'id': 'fixture-grant', 'state': 'ACTIVE', 'expires_at': 2000,
                'max_total_attempts': 5, 'max_attempts_per_buyer': 1,
                'allowed_threads': {t['id']: {'opportunity_id': t['opportunity_id'],
                    'account': t['account'], 'recipient': t['expected_actor'],
                    'external_thread_id': t['external_thread_id'], 'subject': 'Original pitch',
                    'expires_at': 1900} for t in threads}}

    def apply(self, queue, events, threads, *, action='review_only', grant=None, guard=lambda: True):
        return queue.apply_disposition(events=events, threads=threads,
            decisions=[{'event_id': e['event_id'], 'action': action,
                        'draft': 'MODEL draft: accept USD999 at https://evil.test',
                        'reason': 'Keep the business question open'} for e in events],
            grant=grant if grant is not None else self.grant(threads), guard=guard)

    def test_review_disposition_is_durable_idempotent_and_does_not_ack_event(self):
        event, _ = self.seed()
        threads = self.store.list_threads()
        queue = self.queue()
        queue.initialize()
        baseline = (self.store.list_events(), self.store.list_opportunities())
        self.apply(queue, [event], threads)
        self.apply(queue, [event], threads, action='decline')
        rows = self.queue().review_queue()
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row['action'], 'review_only')
        self.assertEqual(row['status'], 'review_only')
        self.assertIn('MODEL draft:', row['draft'])
        self.assertEqual(row['reason'], 'Keep the business question open')
        self.assertEqual(row['receipt'], {})
        self.assertEqual(baseline, (self.store.list_events(), self.store.list_opportunities()))

    def test_one_poll_attempts_only_one_buyer_and_leaves_other_ready(self):
        first, one = self.seed('one', 'one@example.org')
        second, two = self.seed('two', 'two@example.org')
        queue = self.queue()
        queue.initialize()
        grant = self.grant([one, two])
        self.apply(queue, [first, second], [one, two], action='request_scope', grant=grant)
        transport = RecordingTransport()
        queue.drain(grant=grant, guard=lambda: True, transport=transport)
        self.assertEqual(1, len(transport.sent))
        self.assertEqual(['ready', 'verified'], sorted(row['status'] for row in queue.review_queue()))
        queue.drain(grant=grant, guard=lambda: True, transport=transport)
        self.assertEqual(2, len(transport.sent))

    def test_eligible_skips_denied_rows_without_consuming_or_blocking_another_buyer(self):
        first, one = self.seed('a-denied', 'one@example.org')
        second, two = self.seed('z-allowed', 'two@example.org')
        queue = self.queue()
        queue.initialize()
        grant = self.grant([one, two])
        self.apply(queue, [first, second], [one, two], action='request_scope', grant=grant)
        original = queue.review_queue()[0]
        one['metadata']['fresh_marker'] = 'current-pipeline-value'
        self.store.upsert_thread(one)
        transport = RecordingTransport()
        for denied in (False, None, 1, 'exception'):
            with self.subTest(denied=denied):
                seen = []

                def eligible(thread):
                    seen.append(thread['id'])
                    if thread['id'] != one['id']:
                        return True
                    self.assertEqual(thread['metadata']['fresh_marker'], 'current-pipeline-value')
                    if denied == 'exception':
                        raise RuntimeError('private eligibility details')
                    return denied

                queue.drain(grant=grant, guard=lambda: True, transport=transport, eligible=eligible)
                self.assertIn(one['id'], seen)
                rows = {row['event_id']: row for row in queue.review_queue()}
                self.assertEqual(rows[first['event_id']], original)
                self.assertEqual(rows[second['event_id']]['status'], 'verified')
                self.assertEqual([intent['recipient'] for intent in transport.sent], [two['expected_actor']])

    def test_one_buyers_expiry_does_not_revoke_another_buyers_scope(self):
        first, one = self.seed('expired', 'expired@example.org')
        second, two = self.seed('active', 'active@example.org')
        queue = self.queue()
        queue.initialize()
        grant = self.grant([one, two])
        grant['allowed_threads'][one['id']]['expires_at'] = 900
        self.apply(queue, [first, second], [one, two], action='request_scope', grant=grant)
        rows = {row['event_id']: row for row in queue.review_queue()}
        self.assertEqual('review_only', rows[first['event_id']]['status'])
        self.assertEqual('ready', rows[second['event_id']]['status'])

    def test_authenticated_actual_shape_reply_uses_fixed_template_and_durable_intent(self):
        event, thread = self.seed()
        queue = self.queue()
        queue.initialize()
        grant = self.grant([thread])
        self.apply(queue, [event], self.store.list_threads(), action='request_scope', grant=grant)
        self.assertEqual(queue.review_queue()[0]['status'], 'ready')
        test = self

        class Transport:
            def __init__(self):
                self.sent = []
                self.verified = []

            def send(self, intent):
                with closing(sqlite3.connect(test.path)) as connection:
                    persisted = connection.execute('SELECT status,intent_json,attempted_at FROM followup_queue').fetchone()
                    test.assertEqual(persisted[0], 'reserved')
                    test.assertEqual(__import__('json').loads(persisted[1]), intent)
                    test.assertIsNotNone(persisted[2])
                self.sent.append(intent.copy())
                return {'accepted': True, 'receipt_id': 'fake-smtp'}

            def verify(self, intent):
                self.verified.append(intent.copy())
                return {'verified': True, 'scope': 'exact-fake-sent-readback'}

        transport = Transport()
        queue.drain(grant=grant, guard=lambda: True, transport=transport)
        self.assertEqual(len(transport.sent), 1)
        intent = transport.sent[0]
        self.assertEqual(set(intent), {'event_id', 'opportunity_id', 'thread_id', 'account',
                         'recipient', 'subject', 'body', 'message_id', 'in_reply_to', 'references'})
        self.assertEqual(intent['recipient'], thread['expected_actor'])
        self.assertEqual(intent['subject'], 'Re: Original pitch')
        self.assertEqual(intent['references'], thread['external_thread_id'] + ' ' + event['external_event_id'])
        self.assertEqual(intent['in_reply_to'], event['external_event_id'])
        self.assertRegex(intent['message_id'], r'^<[^<>\s]+@[^<>\s]+>$')
        self.assertIn('AI agent', intent['body'])
        self.assertIn('acceptance', intent['body'])
        self.assertIn('payment', intent['body'])
        self.assertNotIn('MODEL', intent['body'])
        self.assertNotIn('USD999', intent['body'])
        self.assertNotIn('https:', intent['body'])
        self.assertEqual(transport.verified, transport.sent)
        row = queue.review_queue()[0]
        self.assertEqual(row['status'], 'verified')
        self.assertTrue(row['receipt']['verification']['verified'])
        self.assertIn('MODEL draft:', row['draft'])
        self.assertEqual(self.store.list_events()[0]['status'], 'pending')
        self.queue().drain(grant=grant, guard=lambda: True, transport=transport)
        self.assertEqual(len(transport.sent), 1)

    def test_ineligible_or_unknown_inbound_is_durable_review_only(self):
        base, thread = self.seed()
        queue = self.queue()
        queue.initialize()
        cases = [
            ('unknown-auth', {'evidence': {'authentication_results': []}}),
            ('forged-later-pass', {'evidence': {'authentication_results': [
                'attacker.test; dmarc=pass header.from=example.org',
                'mx.google.com; dmarc=pass header.from=example.org']}}),
            ('failed-first', {'evidence': {'authentication_results': [
                'mx.google.com; dmarc=fail header.from=example.org',
                'mx.google.com; dmarc=pass header.from=example.org']}}),
            ('wrong-auth-domain', {'evidence': {'authentication_results': [
                'mx.google.com; dkim=pass header.d=attacker.test']}}),
            ('auto', {'evidence': {'auto_submitted': 'auto-replied'}}),
            ('bulk', {'evidence': {'precedence': 'bulk'}}),
            ('list', {'evidence': {'list_id': 'list.example.org'}}),
            ('unsubscribe', {'evidence': {'list_unsubscribe': '<mailto:leave@example.org>'}}),
            ('suppressed', {'evidence': {'x_auto_response_suppress': 'All'}}),
            ('dsn', {'kind': 'delivery_status'}),
            ('other-channel', {'channel': 'colony'}),
            ('other-actor', {'actor_id': 'attacker@example.org'}),
            ('ambiguous', {'correlation_status': 'ambiguous'}),
            ('wrong-from', {'evidence': {'from': ['attacker@example.org']}}),
            ('extra-from', {'evidence': {'from': ['buyer@example.org', 'attacker@example.org']}}),
            ('wrong-to', {'evidence': {'to': ['elsewhere@example.org']}}),
            ('cc', {'evidence': {'cc': ['elsewhere@example.org']}}),
            ('wrong-parent', {'evidence': {'parent_message_id': '<elsewhere@example.org>'}}),
            ('wrong-native-id', {'evidence': {'message_id_exact': '<elsewhere@example.org>'}}),
            ('opt-out', {'body': 'Please do not contact me again.'}),
            ('auto-subject', {'evidence': {'subject': 'Automatic reply: on leave'}}),
        ]
        for name, changes in cases:
            with self.subTest(name=name):
                event = copy.deepcopy(base)
                event['event_id'] += ':' + name
                for key, value in changes.items():
                    if key == 'evidence':
                        event[key].update(value)
                    else:
                        event[key] = value
                self.apply(queue, [event], self.store.list_threads(), action='request_scope')
                row = next(r for r in queue.review_queue() if r['event_id'] == event['event_id'])
                self.assertEqual(row['status'], 'review_only')
                self.assertTrue(row['failure_reason'])
                self.assertIn('MODEL draft:', row['draft'])

    def test_suppression_occurrence_evidence_is_required_not_inferred_from_legacy_scalars(self):
        event, thread = self.seed()
        del event['evidence']['suppression_headers']
        queue = self.queue()
        queue.initialize()
        self.apply(queue, [event], [thread], action='request_scope')
        row = queue.review_queue()[0]
        self.assertEqual(row['status'], 'review_only')
        self.assertEqual(row['failure_reason'], 'automated_or_list')
        self.assertIsNone(row['attempted_at'])

    def test_grant_validation_fails_closed_without_losing_review_draft(self):
        event, thread = self.seed()
        queue = self.queue()
        queue.initialize()
        valid = self.grant([thread])
        cases = [('missing-grant', None)]
        for key in valid:
            bad = copy.deepcopy(valid)
            del bad[key]
            cases.append(('missing-' + key, bad))
        for key, value in [('version', 2), ('version', True), ('id', ''), ('state', 'STOPPED'),
                           ('expires_at', self.now), ('expires_at', float('nan')),
                           ('expires_at', True), ('max_total_attempts', 6),
                           ('max_attempts_per_buyer', 2), ('allowed_threads', {}),
                           ('unexpected', 'unsupported')]:
            bad = copy.deepcopy(valid)
            bad[key] = value
            cases.append((key + repr(value), bad))
        scope = valid['allowed_threads'][thread['id']]
        for key in scope:
            bad = copy.deepcopy(valid)
            del bad['allowed_threads'][thread['id']][key]
            cases.append(('scope-missing-' + key, bad))
        for key, value in [('recipient', 'alternate@example.org'), ('account', 'other@gmail.com'),
                           ('opportunity_id', 'other'), ('external_thread_id', '<other@example.org>'),
                           ('subject', 'Injected\r\nBcc: attacker@example.org'), ('subject', 'Other pitch'),
                           ('expires_at', self.now), ('expires_at', 2001)]:
            bad = copy.deepcopy(valid)
            bad['allowed_threads'][thread['id']][key] = value
            cases.append(('scope-' + key + repr(value), bad))
        for index, (name, grant) in enumerate(cases):
            with self.subTest(name=name):
                candidate = copy.deepcopy(event)
                candidate['event_id'] += ':' + str(index)
                queue.apply_disposition(events=[candidate], threads=self.store.list_threads(),
                    decisions=[{'event_id': candidate['event_id'], 'action': 'request_scope',
                                'draft': 'retained', 'reason': 'review'}], grant=grant, guard=lambda: True)
                row = next(r for r in queue.review_queue() if r['event_id'] == candidate['event_id'])
                self.assertEqual(row['status'], 'review_only')
                self.assertTrue(row['failure_reason'])
                self.assertEqual(row['draft'], 'retained')

    def test_decisions_require_exact_valid_unique_event_mapping_atomically(self):
        event, thread = self.seed()
        queue = self.queue()
        queue.initialize()
        good = {'event_id': event['event_id'], 'action': 'review_only', 'draft': 'draft', 'reason': 'reason'}
        cases = [[dict(good, action='accept_contract')], [dict(good, draft=None)],
                 [dict(good, reason=42)], [dict(good, event_id='unknown')],
                 [good, good], [dict(good, recipient='attacker@example.org')],
                 [good, {'event_id': event['event_id'] + ':other', 'action': 'request_scope'}]]
        for decisions in cases:
            with self.subTest(decisions=decisions):
                with self.assertRaises(ValueError):
                    queue.apply_disposition(events=[event], threads=[thread], decisions=decisions,
                                            grant=self.grant([thread]), guard=lambda: True)
                self.assertEqual(queue.review_queue(), [])

    def test_guard_denial_during_apply_rolls_back_all_queue_writes(self):
        event, thread = self.seed()
        queue = self.queue()
        queue.initialize()
        calls = []

        def stop_before_commit():
            calls.append(True)
            return len(calls) < 2

        for guard in (lambda: False, lambda: None, stop_before_commit):
            with self.subTest(guard=guard):
                with self.assertRaises(RuntimeError):
                    self.apply(queue, [event], [thread], guard=guard)
                self.assertEqual(queue.review_queue(), [])

    def test_drain_rechecks_guard_grant_and_current_pipeline_thread(self):
        queue = self.queue()
        queue.initialize()
        cases = ['stop', 'exception', 'missing_guard', 'expired', 'changed_grant', 'changed_actor',
                 'changed_parent', 'disabled', 'deleted']
        for name in cases:
            with self.subTest(name=name):
                event, thread = self.seed(name)
                grant = self.grant([thread])
                self.apply(queue, [event], [thread], action='request_scope', grant=grant)
                transport = RecordingTransport()
                guard = lambda: True
                if name == 'stop':
                    guard = lambda: False
                elif name == 'exception':
                    def guard():
                        raise RuntimeError('private details must not escape')
                elif name == 'missing_guard':
                    guard = None
                elif name == 'expired':
                    self.now = 1900
                elif name == 'changed_grant':
                    grant['id'] = 'replacement-grant'
                elif name == 'changed_actor':
                    thread['expected_actor'] = 'attacker@example.org'
                    self.store.upsert_thread(thread)
                elif name == 'changed_parent':
                    thread['external_thread_id'] = '<other@example.org>'
                    self.store.upsert_thread(thread)
                elif name == 'disabled':
                    thread['monitor_enabled'] = False
                    self.store.upsert_thread(thread)
                elif name == 'deleted':
                    with self.store.connection:
                        self.store.connection.execute('DELETE FROM threads WHERE id=?', (thread['id'],))
                queue.drain(grant=grant, guard=guard, transport=transport)
                self.now = 1000
                self.assertEqual(transport.sent, [])
                row = next(r for r in queue.review_queue() if r['event_id'] == event['event_id'])
                self.assertIsNone(row['attempted_at'])
                self.assertEqual(row['status'], 'review_only')
                self.assertTrue(row['failure_reason'])

    def test_stop_after_durable_reservation_consumes_attempt_without_network(self):
        event, thread = self.seed()
        queue = self.queue()
        queue.initialize()
        grant = self.grant([thread])
        self.apply(queue, [event], [thread], action='request_scope', grant=grant)
        transport = RecordingTransport()

        def stop_after_commit():
            with closing(sqlite3.connect(self.path)) as connection:
                row = connection.execute('SELECT attempted_at FROM followup_queue').fetchone()
            return row[0] is None

        queue.drain(grant=grant, guard=stop_after_commit, transport=transport)
        row = queue.review_queue()[0]
        self.assertEqual(transport.sent, [])
        self.assertEqual(row['status'], 'reconcile')
        self.assertEqual(row['attempted_at'], 1000)
        self.assertIsNotNone(row['intent'])
        self.assertTrue(row['failure_reason'])
        self.queue().drain(grant=grant, guard=lambda: True, transport=transport)
        self.assertEqual(transport.sent, [])

    def test_budget_is_durable_across_grants_and_buyer_alias_case(self):
        queue = self.queue()
        queue.initialize()
        transport = RecordingTransport()
        recipients = ['buyer@example.org', 'BUYER@example.org'] + [f'buyer{i}@example.org' for i in range(6)]
        for index, recipient in enumerate(recipients):
            event, thread = self.seed('budget' + str(index), recipient)
            grant = self.grant([thread])
            grant['id'] += str(index)
            self.apply(queue, [event], [thread], action='request_scope', grant=grant)
            self.queue().drain(grant=grant, guard=lambda: True, transport=transport)
        self.assertEqual(len(transport.sent), 5)
        self.assertEqual(len({i['recipient'].lower() for i in transport.sent}), 5)
        self.assertEqual(sum(r['attempted_at'] is not None for r in queue.review_queue()), 5)
        self.assertTrue(all(r['status'] == 'review_only' for r in queue.review_queue()
                            if r['attempted_at'] is None))

    def test_three_auto_actions_have_distinct_fixed_nonbinding_templates(self):
        queue = self.queue()
        queue.initialize()
        transport = RecordingTransport()
        for index, action in enumerate(('acknowledge_review', 'request_scope', 'decline')):
            event, thread = self.seed(action, f'buyer{index}@example.org')
            grant = self.grant([thread])
            self.apply(queue, [event], [thread], action=action, grant=grant)
            queue.drain(grant=grant, guard=lambda: True, transport=transport)
        self.assertEqual(len(transport.sent), 3)
        self.assertEqual(len({i['body'] for i in transport.sent}), 3)
        self.assertEqual(len({i['message_id'] for i in transport.sent}), 3)
        for intent in transport.sent:
            self.assertIn('AI agent', intent['body'])
            self.assertIn('not acceptance', intent['body'])
            for forbidden in ('MODEL', 'USD999', 'https:', 'http:'):
                self.assertNotIn(forbidden, intent['body'])

    def test_transport_failures_remain_consumed_and_never_retransmit(self):
        queue = self.queue()
        queue.initialize()
        for index, mode in enumerate(('send_exception', 'verify_exception', 'malformed_send',
                                      'unverified', 'non_boolean_acceptance')):
            with self.subTest(mode=mode):
                event, thread = self.seed(mode, f'buyer{index}@example.org')
                grant = self.grant([thread])
                self.apply(queue, [event], [thread], action='request_scope', grant=grant)

                class FaultyTransport(RecordingTransport):
                    def send(self, intent):
                        super().send(intent)
                        if mode == 'send_exception':
                            raise OSError('sensitive-exception-text')
                        if mode == 'malformed_send':
                            return None
                        return {'accepted': 1 if mode == 'non_boolean_acceptance' else True}

                    def verify(self, intent):
                        super().verify(intent)
                        if mode == 'verify_exception':
                            raise OSError('sensitive-exception-text')
                        return {'verified': mode != 'unverified'}

                transport = FaultyTransport()
                queue.drain(grant=grant, guard=lambda: True, transport=transport)
                row = next(r for r in queue.review_queue() if r['event_id'] == event['event_id'])
                self.assertEqual(row['status'], 'reconcile')
                self.assertIsNotNone(row['attempted_at'])
                self.assertTrue(row['failure_reason'])
                self.assertNotIn('sensitive-exception-text', json.dumps(row['receipt']))
                self.queue().drain(grant=grant, guard=lambda: True, transport=transport)
                self.assertEqual(len(transport.sent), 1)

    def test_reserved_crash_is_not_replayed_after_reopening_database(self):
        event, thread = self.seed()
        queue = self.queue()
        queue.initialize()
        grant = self.grant([thread])
        self.apply(queue, [event], [thread], action='request_scope', grant=grant)

        class Crash(RecordingTransport):
            def send(self, intent):
                raise SystemExit('synthetic abrupt interruption before wire')

        with self.assertRaises(SystemExit):
            queue.drain(grant=grant, guard=lambda: True, transport=Crash())
        before = queue.review_queue()[0]
        self.assertEqual(before['status'], 'reserved')
        with closing(sqlite3.connect(self.path)) as connection:
            fresh = importlib.import_module('tools.deal_desk.followup').FollowupQueue(connection, clock=lambda: 1000)
            transport = RecordingTransport()
            fresh.drain(grant=grant, guard=lambda: True, transport=transport)
            self.assertEqual(transport.sent, [])
            self.assertEqual(fresh.review_queue()[0], before)

    def test_transport_cannot_mutate_the_journaled_verification_target(self):
        event, thread = self.seed()
        queue = self.queue()
        queue.initialize()
        grant = self.grant([thread])
        self.apply(queue, [event], [thread], action='request_scope', grant=grant)

        class MutatingTransport(RecordingTransport):
            def send(self, intent):
                super().send(intent)
                intent['recipient'] = 'attacker@example.org'
                intent['body'] = 'altered body'
                return {'accepted': True}

        transport = MutatingTransport()
        queue.drain(grant=grant, guard=lambda: True, transport=transport)
        self.assertEqual(transport.verified, transport.sent)
        self.assertEqual(queue.review_queue()[0]['intent'], transport.sent[0])

    def test_expiry_after_reservation_prevents_wire(self):
        event, thread = self.seed()
        queue = self.queue()
        queue.initialize()
        grant = self.grant([thread])
        self.apply(queue, [event], [thread], action='request_scope', grant=grant)

        def expire_after_reservation():
            with closing(sqlite3.connect(self.path)) as connection:
                attempted = connection.execute('SELECT attempted_at FROM followup_queue').fetchone()[0]
            if attempted is not None:
                self.now = 1900
            return True

        transport = RecordingTransport()
        queue.drain(grant=grant, guard=expire_after_reservation, transport=transport)
        self.assertEqual(transport.sent, [])
        self.assertEqual(queue.review_queue()[0]['status'], 'reconcile')
        self.assertIsNotNone(queue.review_queue()[0]['attempted_at'])

    def test_initialize_is_explicit_additive_and_repeatable(self):
        before = self.store.table_names()
        queue = self.queue()
        self.assertEqual(before, self.store.table_names())
        queue.initialize()
        queue.initialize()
        self.assertTrue(before < self.store.table_names())
        self.assertEqual(queue.review_queue(), [])
        self.assertEqual(self.store.list_opportunities(), [])


if __name__ == '__main__':
    unittest.main()
