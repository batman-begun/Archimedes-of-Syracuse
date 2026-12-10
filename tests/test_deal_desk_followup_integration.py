"""Offline cross-component regressions; SMTP/IMAP handles are injected only."""
from __future__ import annotations

from contextlib import closing
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
import hashlib
import json
import os
import sqlite3
from pathlib import Path
import unittest
from unittest.mock import patch

import test_deal_desk_followup as followup_fixtures
import test_deal_desk_gmail as gmail_fixtures
from test_deal_desk_outbound import Adapter, HOME, IMAP, SMTP
from tools.deal_desk import gmail_adapter, outbound


class FollowupIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = followup_fixtures.FollowupTests('test_initialize_is_explicit_additive_and_repeatable')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.env = patch.dict(os.environ, {'HERMES_HOME': str(HOME)})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.event, self.thread = self.fixture.seed()
        self.queue = self.fixture.queue()
        self.queue.initialize()
        self.grant = self.fixture.grant([self.thread])
        self.event = self.collected_reply(self.event['external_event_id'])
        self.fixture.apply(self.queue, [self.event], [self.thread],
                           action='request_scope', grant=self.grant)
        self.imap = IMAP()
        test = self

        class PersistingSMTP(SMTP):
            def send_message(self, message, *, from_addr, to_addrs):
                # Read another connection: the exact intent predates the wire.
                with closing(sqlite3.connect(test.fixture.path)) as connection:
                    status, raw, attempted = connection.execute(
                        'SELECT status,intent_json,attempted_at FROM followup_queue').fetchone()
                test.assertEqual(status, 'reserved')
                test.assertIsNotNone(attempted)
                test.assertEqual(json.loads(raw)['message_id'], str(message['Message-ID']))
                test.imap.raw = message.as_bytes(policy=policy.SMTP)
                return super().send_message(message, from_addr=from_addr, to_addrs=to_addrs)

        self.smtp = PersistingSMTP()
        self.adapter = Adapter(smtp=self.smtp, imap=self.imap)
        self.transport = outbound.GmailTransport(
            profile_home=HOME, approved_profile_home=HOME,
            guard=lambda: True, adapter_factory=lambda: self.adapter,
            smtp_factory=lambda **kwargs: self.smtp, conn_factory=lambda **kwargs: self.imap)

    def collected_reply(self, native_id, *, body='Can you explain the work?', subtype='plain', headers=(),
                        raw_transform=lambda raw: raw):
        message = EmailMessage(policy=policy.SMTP)
        for header, value in [('From', self.thread['expected_actor']), ('To', self.thread['account']),
                              ('Subject', 'Re: Original pitch'), ('Message-ID', native_id),
                              ('In-Reply-To', self.thread['external_thread_id']),
                              ('Authentication-Results', 'mx.google.com; dmarc=pass header.from=example.org')]:
            message[header] = value
        for header, value in headers:
            message[header] = value
        message.set_content(body, subtype=subtype)
        fake = gmail_fixtures.FakeIMAP({
            '[Gmail]/Sent Mail': {1: gmail_fixtures._plain_message(
                self.thread['external_thread_id'], sender=self.thread['account'],
                recipient=self.thread['expected_actor'], subject='Original pitch')},
            'INBOX': {42: raw_transform(message.as_bytes())}, '[Gmail]/All Mail': {}})
        with patch.dict(os.environ, {'HERMES_HOME': str(Path.home() / '.hermes/profiles/archimedes')}):
            result = gmail_adapter.collect([self.thread], {}, conn_factory=gmail_fixtures._factory(fake))
        self.assertEqual(result['errors'], [gmail_fixtures.DSN_UNKNOWN])
        self.assertEqual(len(result['events']), 1)
        return result['events'][0]

    def test_collected_html_only_or_empty_body_retains_review_without_attempt(self):
        for name, subtype, body in [('html-optout', 'html', '<p>Please do not contact me again.</p>'),
                                    ('empty', 'plain', ''), ('whitespace', 'plain', ' \t\n'),
                                    ('unsupported', 'calendar', 'BEGIN:VCALENDAR')]:
            with self.subTest(name=name):
                event = self.collected_reply('<' + name + '@example.org>', body=body, subtype=subtype)
                self.fixture.apply(self.queue, [event], [self.thread],
                                   action='request_scope', grant=self.grant)
                row = next(row for row in self.queue.review_queue() if row['event_id'] == event['event_id'])
                self.assertEqual(row['status'], 'review_only')
                self.assertEqual(row['failure_reason'], 'inbound_content_invalid')
                self.assertIsNone(row['attempted_at'])
                self.assertIn('MODEL draft:', row['draft'])

    def test_undecodable_collected_body_is_retained_for_review_not_replaced_and_sent(self):
        for name, transform in [
                ('invalid-utf8', lambda raw: raw.replace(b'Can you explain the work?', b'Cannot decode \xff')),
                ('unknown-charset', lambda raw: raw.replace(b'charset="utf-8"', b'charset="unknown-fixture"'))]:
            with self.subTest(name=name):
                event = self.collected_reply('<' + name + '@example.org>', raw_transform=transform)
                self.fixture.apply(self.queue, [event], [self.thread], action='request_scope', grant=self.grant)
                row = next(r for r in self.queue.review_queue() if r['event_id'] == event['event_id'])
                self.assertEqual(row['status'], 'review_only')
                self.assertEqual(row['failure_reason'], 'inbound_content_invalid')
                self.assertIsNone(row['attempted_at'])
                self.assertIn('MODEL draft:', row['draft'])

    def test_duplicate_suppression_headers_preserve_all_occurrences_and_deny_auto_reply(self):
        for header, key, first, second in [
                ('Auto-Submitted', 'auto_submitted', 'no', 'auto-replied'),
                ('Auto-Submitted', 'auto_submitted', 'no', 'no'),
                ('Precedence', 'precedence', 'normal', 'bulk'),
                ('Precedence', 'precedence', 'normal', 'normal'),
                ('List-ID', 'list_id', '', 'list.example.org'),
                ('List-Unsubscribe', 'list_unsubscribe', '', '<mailto:leave@example.org>'),
                ('X-Auto-Response-Suppress', 'x_auto_response_suppress', '', 'All')]:
            with self.subTest(header=header, second=second):
                native_id = '<' + key + '-' + (second if second in ('no', 'normal') else 'conflict') + '@example.org>'
                event = self.collected_reply(native_id,
                    headers=[(header, first), (header.lower(), second)])
                self.fixture.apply(self.queue, [event], [self.thread], action='request_scope', grant=self.grant)
                row = next(r for r in self.queue.review_queue() if r['event_id'] == event['event_id'])
                self.assertEqual(row['status'], 'review_only')
                self.assertEqual(row['failure_reason'], 'automated_or_list')
                self.assertEqual(event['evidence']['suppression_headers'][key], [first, second])
                self.assertIsNone(row['attempted_at'])
                self.assertIn('MODEL draft:', row['draft'])

    def test_transport_factory_is_lazy_and_receives_the_selected_live_guard(self):
        guards = []
        later_event, later_thread = self.fixture.seed('z-later')
        self.fixture.apply(self.queue, [later_event], [later_thread],
                           action='review_only', grant=self.grant)

        def factory(selected_guard):
            self.assertEqual(self.queue.review_queue()[0]['status'], 'reserved')
            self.assertIs(selected_guard(), True)
            guards.append(selected_guard)
            return self.transport.with_guard(selected_guard)

        rows = self.queue.drain(grant=self.grant, guard=lambda: True, transport=factory)
        self.assertEqual(len(guards), 1, rows[0]['receipt'])
        self.assertEqual(rows[0]['status'], 'verified', rows[0]['receipt'])
        self.assertEqual(len([c for c in self.smtp.calls if c[0] == 'send']), 1)
        self.assertIs(guards[0](), True, 'The guard must remain bound to the reserved row, not the loop cursor')
        self.fixture.now = self.grant['allowed_threads'][self.thread['id']]['expires_at']
        self.assertIs(guards[0](), False)
        self.queue.drain(grant=self.grant, guard=lambda: True, transport=factory)
        self.assertEqual(len(guards), 1)

    def test_selected_expiry_during_smtp_login_blocks_send_with_global_lease_live(self):
        self.fixture.now = 1800
        global_guard = lambda: self.fixture.now < 1950
        self.transport.guard = global_guard
        login = self.smtp.login

        def expire_selected_scope(account, password):
            result = login(account, password)
            self.fixture.now = self.grant['allowed_threads'][self.thread['id']]['expires_at']
            return result

        self.smtp.login = expire_selected_scope
        rows = self.queue.drain(grant=self.grant, guard=global_guard, transport=self.transport)
        self.assertIs(global_guard(), True)
        self.assertLess(self.fixture.now, self.grant['expires_at'])
        self.assertEqual(len([c for c in self.smtp.calls if c[0] == 'login']), 1)
        self.assertEqual([c for c in self.smtp.calls if c[0] == 'send'], [])
        self.assertEqual(rows[0]['status'], 'reconcile')
        self.assertFalse(rows[0]['receipt']['send']['attempted'])
        self.assertEqual(rows[0]['receipt']['send']['error'], 'guard_rejected')
        self.assertNotIn(('quit',), self.smtp.calls)
        self.assertIn(('close',), self.smtp.calls)
        self.assertEqual(self.imap.calls, [])
        # Binding must never mutate the caller's reusable transport.
        self.assertIs(self.transport.guard, global_guard)
        self.fixture.now = 1800
        self.queue.drain(grant=self.grant, guard=global_guard, transport=self.transport)
        self.assertEqual(len([c for c in self.smtp.calls if c[0] == 'login']), 1)

    def assert_login_change_blocks_send(self, change, *, eligible=None, guard=lambda: True, factory=False):
        native_login = self.smtp.login
        selected_guards = []

        def login(account, password):
            result = native_login(account, password)
            change()
            return result

        def make_transport(selected_guard):
            selected_guards.append(selected_guard)
            return self.transport  # Queue must bind even an otherwise unguarded real result.

        self.smtp.login = login
        rows = self.queue.drain(grant=self.grant, guard=guard, eligible=eligible,
                                transport=make_transport if factory else self.transport)
        self.assertEqual(len([c for c in self.smtp.calls if c[0] == 'login']), 1)
        self.assertEqual([c for c in self.smtp.calls if c[0] == 'send'], [])
        self.assertEqual(rows[0]['status'], 'reconcile')
        self.assertIsNotNone(rows[0]['attempted_at'])
        self.assertFalse(rows[0]['receipt']['send']['attempted'])
        self.assertEqual(rows[0]['receipt']['send']['error'], 'guard_rejected')
        self.assertEqual(self.imap.calls, [])
        if factory:
            self.assertEqual(len(selected_guards), 1)
            self.assertIs(selected_guards[0](), False)

    def test_factory_real_transport_has_selected_expiry_at_final_pre_send_gate(self):
        self.fixture.now = 1800
        global_guard = lambda: self.fixture.now < 1950
        self.transport.guard = global_guard
        self.assert_login_change_blocks_send(lambda: setattr(self.fixture, 'now', 1900),
                                              guard=global_guard, factory=True)
        self.assertIs(global_guard(), True)

    def test_selected_eligible_is_rechecked_with_fresh_pipeline_thread_after_login(self):
        def block_current_thread():
            self.thread['metadata']['blocked'] = True
            self.fixture.store.upsert_thread(self.thread)

        self.assert_login_change_blocks_send(block_current_thread, factory=True,
            eligible=lambda thread: thread['metadata'].get('blocked') is not True)

    def test_current_pipeline_identity_is_rechecked_after_login(self):
        def change_actor():
            self.thread['expected_actor'] = 'other@example.org'
            self.fixture.store.upsert_thread(self.thread)

        self.assert_login_change_blocks_send(change_actor)

    def test_current_grant_is_rechecked_after_login(self):
        self.assert_login_change_blocks_send(lambda: self.grant.update(id='replacement-grant'))

    def test_global_guard_is_composed_with_selected_guard_after_login(self):
        active = [True]
        self.assert_login_change_blocks_send(lambda: active.__setitem__(0, False),
                                              guard=lambda: active[0], factory=True)

    def test_unknown_real_smtp_outcome_is_consumed_without_blind_retry(self):
        send = self.smtp.send_message

        def unknown(message, *, from_addr, to_addrs):
            send(message, from_addr=from_addr, to_addrs=to_addrs)
            raise TimeoutError('synthetic unknown outcome')

        self.smtp.send_message = unknown
        rows = self.queue.drain(grant=self.grant, guard=lambda: True, transport=self.transport)
        self.assertEqual(rows[0]['status'], 'reconcile')
        self.assertIs(rows[0]['receipt']['send']['unknown'], True)
        self.assertIs(rows[0]['receipt']['verification']['verified'], True)
        self.queue.drain(grant=self.grant, guard=lambda: True, transport=self.transport)
        self.assertEqual(len([c for c in self.smtp.calls if c[0] == 'send']), 1)

    def test_selected_expiry_between_imap_size_and_peek_uses_only_local_cleanup(self):
        native_uid = self.imap.uid

        def expire_after_size(operation, *args):
            result = native_uid(operation, *args)
            if operation == 'fetch' and args[-1] == '(UID RFC822.SIZE)':
                self.fixture.now = self.grant['allowed_threads'][self.thread['id']]['expires_at']
            return result

        self.imap.uid = expire_after_size
        rows = self.queue.drain(grant=self.grant, guard=lambda: True, transport=self.transport)
        self.assertEqual(len([c for c in self.smtp.calls if c[0] == 'send']), 1)
        self.assertEqual(rows[0]['status'], 'reconcile')
        self.assertEqual(rows[0]['receipt']['verification']['error'], 'guard_rejected')
        self.assertEqual([c for c in self.imap.calls if c[0] == 'fetch' and 'BODY.PEEK' in c[-1]], [])
        self.assertNotIn(('logout',), self.imap.calls)
        self.assertIn(('shutdown',), self.imap.calls)
        self.fixture.now = 1000
        self.queue.drain(grant=self.grant, guard=lambda: True, transport=self.transport)
        self.assertEqual(len([c for c in self.smtp.calls if c[0] == 'send']), 1)

    def test_queue_real_transport_sends_and_exactly_verifies_one_sent_artifact(self):
        rows = self.queue.drain(grant=self.grant, guard=lambda: True, transport=self.transport)
        sends = [call for call in self.smtp.calls if call[0] == 'send']
        self.assertEqual(len(sends), 1, rows[0]['receipt'])
        row = rows[0]
        self.assertEqual(row['status'], 'verified', row['receipt'])
        intent = row['intent']
        self.assertEqual(intent['references'],
                         self.thread['external_thread_id'] + ' ' + self.event['external_event_id'])
        parsed = BytesParser(policy=policy.default).parsebytes(self.imap.raw)
        for header, field in [('From', 'account'), ('To', 'recipient'), ('Subject', 'subject'),
                              ('Message-ID', 'message_id'), ('In-Reply-To', 'in_reply_to'),
                              ('References', 'references')]:
            self.assertEqual([str(value) for value in parsed.get_all(header, [])], [intent[field]])
        self.assertEqual(parsed.get_content(), intent['body'])
        self.assertEqual(str(parsed['Auto-Submitted']), 'auto-replied')
        self.assertFalse(parsed.is_multipart())
        for header in ('Cc', 'Bcc', 'Reply-To', 'Sender'):
            self.assertEqual(parsed.get_all(header, []), [])
        self.assertEqual(sends[0][2:], (intent['account'], [intent['recipient']]))
        self.assertEqual([call for call in self.imap.calls if call[0] == 'search'],
                         [('search', None, '(HEADER Message-ID "' + intent['message_id'] + '")')])
        self.assertTrue(all(call[2] is True for call in self.imap.calls if call[0] == 'select'))
        self.assertEqual(self.imap.flags, b'\\Seen flagged')
        receipt = row['receipt']['verification']
        self.assertIs(receipt['flags_preserved'], True)
        self.assertEqual(receipt['raw_sha256'], hashlib.sha256(self.imap.raw).hexdigest())
        self.assertEqual(len([c for c in self.imap.calls if c[0] == 'fetch' and 'BODY.PEEK[]' in c[-1]]), 1)
        self.assertIn('MODEL draft:', row['draft'])
        self.assertEqual(self.fixture.store.list_events()[0]['status'], 'pending')
        self.queue.drain(grant=self.grant, guard=lambda: True, transport=self.transport)
        self.assertEqual(len([c for c in self.smtp.calls if c[0] == 'send']), 1)
        self.assertEqual(len([c for c in self.imap.calls if c[0] == 'search']), 1)


if __name__ == '__main__':
    unittest.main()
