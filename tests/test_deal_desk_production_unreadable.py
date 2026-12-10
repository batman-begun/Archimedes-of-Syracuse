"""Cross-event unreadable-reply fences with real collectors/transport, fake I/O."""
from email import policy
from email.message import EmailMessage
from pathlib import Path
import os
import unittest
from unittest.mock import patch

import test_deal_desk_followup_integration as integration
import test_deal_desk_gmail as gmail_fixtures
from tools.deal_desk import gmail_adapter, production


class UnreadableReplyProductionTests(unittest.TestCase):
    def check_poll(self, variant, *, archived=False):
        approved_home = os.environ['HERMES_HOME']
        fixture = integration.FollowupIntegrationTests(
            'test_queue_real_transport_sends_and_exactly_verifies_one_sent_artifact')
        fixture.setUp()
        try:
            store, thread = fixture.fixture.store, fixture.thread
            before = fixture.queue.review_queue()[0]
            message = EmailMessage(policy=policy.SMTP)
            for key, value in [('From', thread['expected_actor']), ('To', thread['account']),
                               ('Subject', 'Re: Original pitch'), ('Message-ID', '<newer@example.org>'),
                               ('In-Reply-To', thread['external_thread_id']),
                               ('Authentication-Results',
                                'mx.google.com; dmarc=pass header.from=example.org')]:
                message[key] = value
            subtype, body = {
                'html': ('html', '<p>Please do not contact me again.</p>'),
                'undecodable': ('plain', 'New reply.'),
                'unknown-charset': ('plain', 'New reply.'),
                'empty': ('plain', ''),
                'whitespace': ('plain', ' \t\n'),
                'unsupported': ('calendar', 'BEGIN:VCALENDAR'),
                'plain': ('plain', 'New reply.'),
            }[variant]
            message.set_content(body, subtype=subtype)
            raw = message.as_bytes()
            if variant == 'undecodable':
                raw = raw.replace(b'New reply.', b'New reply \xff')
            elif variant == 'unknown-charset':
                raw = raw.replace(b'charset="utf-8"', b'charset="unknown-fixture"')
            original = gmail_fixtures._plain_message(thread['external_thread_id'],
                sender=thread['account'], recipient=thread['expected_actor'], subject='Original pitch')
            mailboxes = {'[Gmail]/Sent Mail': {1: original}, 'INBOX': {43: raw},
                         '[Gmail]/All Mail': {}}
            collected = []

            def collect(threads, cursors):
                with patch.dict(os.environ, {'HERMES_HOME': approved_home}):
                    result = gmail_adapter.collect(threads, cursors,
                        conn_factory=lambda **kwargs: gmail_fixtures.FakeIMAP(mailboxes))
                collected.append(result)
                return result

            if archived:
                earlier = collect([thread], {})
                newer = earlier['events'][0]
                store.apply_collection(earlier)
                fixture.fixture.apply(fixture.queue, [newer], [thread],
                                      action='review_only', grant=fixture.grant)
                store.ack_event(newer['event_id'], 'prior-triage-not-consent-resolution')
            control = production.ProductionControl(Path(fixture.fixture.temp.name) / 'control.sqlite3',
                                                   clock=lambda: 1000)
            control.initialize(job_id='offline-unreadable', expires_at=2000,
                               max_polls=10, max_model_admissions=8)
            control.transition('ACTIVE')
            for index in range(2):
                production.poll_once(control, store, {'gmail': collect}, queue=fixture.queue,
                    grant=fixture.grant, transport=fixture.transport,
                    execution_id='unreadable-' + str(index), readback=lambda jid, eid: None)
                latest = collected[-1]
                self.assertEqual([gmail_fixtures.DSN_UNKNOWN], latest['errors'])
                self.assertEqual(1, len(latest['events']))
                new_event = latest['events'][0]
                self.assertNotEqual(fixture.event['event_id'], new_event['event_id'])
                if variant == 'plain':
                    self.assertTrue(new_event['body'].strip())
                else:
                    self.assertFalse(new_event['body'].strip())
                sends = [call for call in fixture.smtp.calls if call[0] == 'send']
                old_row = next(row for row in fixture.queue.review_queue()
                               if row['event_id'] == fixture.event['event_id'])
                if variant == 'plain':
                    self.assertEqual(1, len(sends))
                    self.assertEqual('verified', old_row['status'])
                    self.assertTrue(old_row['receipt']['verification']['flags_preserved'])
                else:
                    self.assertEqual([], sends,
                        'Unreadable newer content must fence an older same-buyer queued send')
                    self.assertEqual(before, old_row,
                        'Defer without losing the draft or consuming an attempt')
                    self.assertIn(new_event['event_id'],
                                  [event['event_id'] for event in store.list_events()])
        finally:
            fixture.doCleanups()

    def test_newer_unreadable_reply_defers_older_ready_action(self):
        for variant in ('html', 'undecodable', 'unknown-charset', 'empty', 'whitespace', 'unsupported'):
            with self.subTest(variant=variant):
                self.check_poll(variant)

    def test_archived_unreadable_reply_does_not_imply_resolved_consent(self):
        self.check_poll('html', archived=True)

    def test_readable_plain_reply_still_allows_one_exactly_verified_send(self):
        self.check_poll('plain')


if __name__ == '__main__':
    unittest.main()
