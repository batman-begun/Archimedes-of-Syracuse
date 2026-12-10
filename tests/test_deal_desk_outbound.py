"""Offline-only transport tests; no native configuration is loaded."""
from __future__ import annotations

from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
import os
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any
import unittest
from unittest.mock import patch

from tools.deal_desk import outbound

SCRATCH = Path(os.environ['HERMES_HOME']) / 'cache/scratch'
HOME = SCRATCH / 'outbound-approved-profile'
ACCOUNT = 'sender@example.test'


def intent(**changes):
    value = dict(event_id='event-1', opportunity_id='opp-1', thread_id='thread-1',
                 account=ACCOUNT, recipient='buyer@example.com', subject='Re: scope',
                 body='I am an AI agent. Receipt only; no order accepted.\nXin chào.',
                 message_id='<followup-1@gmail.com>', in_reply_to='<reply-1@example.com>',
                 references='<pitch-1@gmail.com> <reply-1@example.com>')
    value.update(changes)
    return value


class SMTP:
    def __init__(self):
        self.calls = []

    def login(self, account, password) -> tuple[int, bytes]:
        self.calls.append(('login', account))
        return 235, b'ok'

    def send_message(self, message, *, from_addr, to_addrs):
        self.calls.append(('send', message, from_addr, to_addrs))
        return {}

    def quit(self):
        self.calls.append(('quit',))

    def close(self):
        self.calls.append(('close',))


class Adapter:
    _address = ACCOUNT
    _password = 'synthetic-test-only'
    _smtp_host = 'smtp.gmail.com'
    _smtp_port = 587
    _smtp_security = 'starttls'
    _smtp_tls_verify = True
    _imap_host = 'imap.gmail.com'
    _imap_port = 993
    _imap_security = 'tls'
    _imap_tls_verify = True

    def __init__(self, smtp: Any = None, imap: Any = None):
        self.smtp = smtp or SMTP()
        self.imap = imap
        self.calls = []

    def _connect_smtp(self):
        self.calls.append('smtp')
        return self.smtp

    def _connect_imap(self):
        self.calls.append('imap')
        return self.imap


def sent_message(value=None):
    value = value or intent()
    message = EmailMessage(policy=policy.SMTP)
    for header, field in [('From', 'account'), ('To', 'recipient'), ('Subject', 'subject'),
                          ('Message-ID', 'message_id'), ('In-Reply-To', 'in_reply_to'),
                          ('References', 'references')]:
        message[header] = value[field]
    message['Auto-Submitted'] = 'auto-replied'
    message.set_content(value['body'].encode(), maintype='text', subtype='plain', cte='base64')
    message.set_param('charset', 'utf-8')
    return message


class IMAP:
    mailbox = '[Gmail]/Sent "Mail"\\Archive'

    def __init__(self, raw=None):
        self.raw = raw if raw is not None else sent_message().as_bytes()
        self.calls = []
        self.flags = b'\\Seen flagged'
        self.rows = [b'(\\Sent \\HasNoChildren) "/" "[Gmail]/Sent \\"Mail\\"\\\\Archive"']

    def login(self, account, password):
        self.calls.append(('login', account))
        return 'OK', [b'ok']

    def list(self):
        self.calls.append(('list',))
        return 'OK', self.rows

    def select(self, mailbox, *, readonly):
        self.calls.append(('select', mailbox, readonly))
        return 'OK', [b'1']

    def response(self, name):
        return name, [b'123']

    def uid(self, operation, *args):
        self.calls.append((operation, *args))
        if operation == 'search':
            return 'OK', [b'7']
        if operation == 'fetch':
            metadata = b'1 (UID 7 FLAGS (' + self.flags + b') RFC822.SIZE ' + str(len(self.raw)).encode()
            if 'BODY.PEEK' in args[-1]:
                return 'OK', [(metadata + b' BODY[] {0}', self.raw), b')']
            return 'OK', [metadata + b')']
        raise AssertionError('mutation prohibited')

    def logout(self):
        self.calls.append(('logout',))
        return 'BYE', []

    def shutdown(self):
        self.calls.append(('shutdown',))


class OutboundTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {'HERMES_HOME': str(HOME)})
        self.env.start()
        self.addCleanup(self.env.stop)

    def transport(self, adapter=None, **kwargs):
        return outbound.GmailTransport(profile_home=HOME, approved_profile_home=HOME,
                                       guard=lambda: True,
                                       adapter_factory=lambda: adapter or Adapter(), **kwargs)

    def test_invalid_intents_never_reach_any_factory(self):
        bad = [None, {}, intent(account='other@gmail.com'),
               intent(recipient='Buyer <buyer@example.com>'),
               intent(recipient='buyer@example.com,second@example.com'),
               intent(recipient='buyer@example.com\r\nBcc: thief@example.com'),
               intent(recipient=ACCOUNT), intent(recipient=['buyer@example.com']),
               intent(message_id='<x@example.com>\nBcc: x@example.com'),
               intent(message_id='<x@example.com> junk'), intent(message_id=4),
               intent(in_reply_to='missing-brackets'),
               intent(references='<other@example.com>'),
               intent(references=['<reply-1@example.com>']),
               intent(subject='x\r\nBcc: x@example.com'), intent(subject='x' * 513),
               intent(body='\x00secret'), intent(body='x' * 32769),
               intent(body=object()), intent(event_id=''), intent(thread_id='bad\nthread')]
        for extra in ['cc', 'bcc', 'attachments', 'reply_to', 'headers', 'sender', 'to_addrs']:
            bad.append(intent(**{extra: 'not allowed'}))
        for value in bad:
            with self.subTest(value_type=type(value).__name__):
                reached = []
                transport = outbound.GmailTransport(profile_home=HOME, approved_profile_home=HOME,
                    guard=lambda: True, adapter_factory=lambda: reached.append('adapter'),
                    conn_factory=lambda **kw: reached.append('imap'),
                    smtp_factory=lambda **kw: reached.append('smtp'))
                for method, flag in [(transport.send, 'accepted'), (transport.verify, 'verified')]:
                    self.assertIs(method(value)[flag], False)
                self.assertEqual(reached, [])

    def test_profile_pin_is_independent_and_precedes_factories(self):
        for actual, approved, env in [(HOME, None, HOME), (HOME, HOME / 'other', HOME),
                                      (HOME, HOME, HOME / 'other'), (HOME, HOME, '')]:
            with self.subTest(env=str(env)):
                reached = []
                with patch.dict(os.environ, {'HERMES_HOME': str(env)}):
                    transport = outbound.GmailTransport(profile_home=actual,
                        approved_profile_home=approved, guard=lambda: True,
                        adapter_factory=lambda: reached.append('factory'))
                    self.assertFalse(transport.send(intent())['accepted'])
                    self.assertFalse(transport.verify(intent())['verified'])
                self.assertEqual(reached, [])

    def test_guard_rejection_prevents_factory(self):
        for guard in [lambda: False, lambda: None, lambda: 1,
                      lambda: (_ for _ in ()).throw(RuntimeError('private guard detail'))]:
            reached = []
            transport = outbound.GmailTransport(profile_home=HOME, approved_profile_home=HOME,
                guard=guard, adapter_factory=lambda: reached.append('factory'))
            self.assertFalse(transport.send(intent())['accepted'])
            self.assertFalse(transport.verify(intent())['verified'])
            self.assertEqual(reached, [])

    def test_host_address_security_and_certificate_mismatch_prevents_login(self):
        for field, value in [('_address', 'other@gmail.com'), ('_smtp_host', 'evil.example'),
                             ('_imap_host', 'evil.example'), ('_smtp_security', 'plain'),
                             ('_imap_security', 'plain'), ('_smtp_tls_verify', False),
                             ('_imap_tls_verify', False), ('_smtp_port', 25), ('_imap_port', 143), ('_password', '')]:
            adapter = Adapter()
            setattr(adapter, field, value)
            result = self.transport(adapter).send(intent())
            self.assertFalse(result['accepted'], field)
            self.assertEqual(adapter.calls, [], field)
            self.assertEqual(adapter.smtp.calls, [], field)

    def test_guard_immediately_before_login_and_send(self):
        adapter = Adapter()
        active = [True]
        native_connect = adapter._connect_smtp
        def stop_before_login():
            connection = native_connect()
            active[0] = False
            return connection
        adapter._connect_smtp = stop_before_login
        transport = outbound.GmailTransport(profile_home=HOME, approved_profile_home=HOME,
            guard=lambda: active[0], adapter_factory=lambda: adapter)
        self.assertFalse(transport.send(intent())['accepted'])
        self.assertFalse(any(c[0] == 'login' for c in adapter.smtp.calls))
        adapter = Adapter()
        active[0] = True
        def stop_after_login(account, password) -> tuple[int, bytes]:
            active[0] = False
            return 235, b'ok'
        adapter.smtp.login = stop_after_login
        transport = outbound.GmailTransport(profile_home=HOME, approved_profile_home=HOME,
            guard=lambda: active[0], adapter_factory=lambda: adapter)
        self.assertFalse(transport.send(intent())['accepted'])
        self.assertFalse(any(c[0] == 'send' for c in adapter.smtp.calls))

    def test_verify_rejects_every_exact_header_or_full_body_mismatch_without_sending(self):
        for field, value in [('account', 'other@gmail.com'), ('recipient', 'thief@example.com'),
                             ('subject', 'Re: changed'), ('body', intent()['body'] + '\n'),
                             ('body', intent()['body'][:-1]), ('message_id', '<FOLLOWUP-1@gmail.com>'),
                             ('in_reply_to', '<other@example.com>'),
                             ('references', '<other@gmail.com> <reply-1@example.com>')]:
            with self.subTest(field=field):
                imap = IMAP(sent_message(intent(**{field: value})).as_bytes())
                adapter = Adapter(imap=imap)
                self.assertFalse(self.transport(adapter).verify(intent())['verified'])
                self.assertFalse(adapter.smtp.calls)
        for header, value in [('Cc', ''), ('Bcc', 'thief@example.com'),
                              ('Reply-To', 'thief@example.com'), ('Sender', 'thief@example.com'),
                              ('Resent-To', 'thief@example.com'), ('To', 'other@example.com'),
                              ('From', ACCOUNT), ('Subject', 'Re: scope'),
                              ('Message-ID', '<followup-1@gmail.com>')]:
            with self.subTest(header=header):
                raw = (header + ': ' + value + '\r\n').encode() + sent_message().as_bytes()
                self.assertFalse(self.transport(Adapter(imap=IMAP(raw))).verify(intent())['verified'])
        for variant in ['attachment', 'alternative', 'wrong-type', 'disposition', 'automated']:
            message = sent_message()
            if variant == 'attachment':
                message.add_attachment(b'private', maintype='application', subtype='octet-stream', filename='x')
            elif variant == 'alternative':
                message.add_alternative('<p>extra</p>', subtype='html')
            elif variant == 'wrong-type':
                message.replace_header('Content-Type', 'text/html; charset=utf-8')
            elif variant == 'disposition':
                message['Content-Disposition'] = 'attachment'
            else:
                message.replace_header('Auto-Submitted', 'no')
            self.assertFalse(self.transport(Adapter(imap=IMAP(message.as_bytes()))).verify(intent())['verified'])

    def test_verify_detects_flags_changed_during_peek(self):
        imap = IMAP()
        native = imap.uid
        def changed(operation, *args):
            if operation == 'fetch' and 'BODY.PEEK' in args[-1]:
                imap.flags = b'\\Seen \\Deleted'
            return native(operation, *args)
        imap.uid = changed
        self.assertFalse(self.transport(Adapter(imap=imap)).verify(intent())['verified'])

    def test_verify_list_and_search_bounds_fail_before_body_fetch(self):
        cases = [('list_count', [b'(\\All) "/" all'] * 129 + IMAP().rows),
                 ('list_bytes', [b'x' * 33000] + IMAP().rows),
                 ('mailbox_injection', [b'(\\Sent) "/" "Sent\r\nINBOX"']),
                 ('duplicate_sent', IMAP().rows * 2),
                 ('noselect_sent', [b'(\\Sent \\Noselect) "/" sent']),
                 ('search_multiple_chunks', [b'7', b'8']),
                 ('search_count', [b' '.join(str(n).encode() for n in range(1, 12))]),
                 ('search_zero_uid', [b'0'])]
        for name, data in cases:
            with self.subTest(name=name):
                imap = IMAP()
                if name.startswith('search'):
                    native = imap.uid
                    imap.uid = lambda operation, *args: ('OK', data) if operation == 'search' else native(operation, *args)
                else:
                    imap.rows = data
                self.assertFalse(self.transport(Adapter(imap=imap)).verify(intent())['verified'])
                self.assertFalse(any(c[0] == 'fetch' for c in imap.calls))

    def test_verify_unannounced_mime_parameters_and_header_oversize_fail_closed(self):
        for raw in [sent_message().as_bytes().replace(b'charset="utf-8"', b'charset="utf-8"; name="hidden.txt"'),
                    b'X-Pad: ' + b'x' * 32769 + b'\r\n' + sent_message().as_bytes(),
                    sent_message().as_bytes().replace(b'MIME-Version: 1.0', b'MIME-Version: 2.0')]:
            self.assertFalse(self.transport(Adapter(imap=IMAP(raw))).verify(intent())['verified'])

    def test_timeout_or_oversize_prevents_readback_success(self):
        adapter = Adapter(imap=IMAP())
        clock = [0.0]
        def late_connect():
            clock[0] = 46.0
            return adapter.imap
        adapter._connect_imap = late_connect
        with patch.object(outbound.gmail, 'monotonic', side_effect=lambda: clock[0]):
            self.assertFalse(self.transport(adapter).verify(intent())['verified'])
        self.assertFalse(any(c[0] == 'login' for c in adapter.imap.calls))
        imap = IMAP(b'x' * (256 * 1024 + 1))
        self.assertFalse(self.transport(Adapter(imap=imap)).verify(intent())['verified'])
        self.assertFalse(any(c[0] == 'fetch' and 'BODY.PEEK' in c[-1] for c in imap.calls))

    def test_expired_imap_connection_shutdown_is_local_not_logout(self):
        imap = IMAP()
        clock = [0.0]
        closed = []
        imap.shutdown = lambda: closed.append('shutdown')
        adapter = Adapter(imap=imap)
        def late_connect():
            clock[0] = 46.0
            return imap
        adapter._connect_imap = late_connect
        with patch.object(outbound.gmail, 'monotonic', side_effect=lambda: clock[0]):
            self.assertFalse(self.transport(adapter).verify(intent())['verified'])
        self.assertEqual(closed, ['shutdown'])
        self.assertNotIn(('logout',), imap.calls)

    def test_broken_imap_logout_falls_back_to_local_shutdown(self):
        imap = IMAP()
        closed = []
        imap.shutdown = lambda: closed.append('shutdown')
        def broken_logout():
            raise OSError('private')
        imap.logout = broken_logout
        self.assertTrue(self.transport(Adapter(imap=imap)).verify(intent())['verified'])
        self.assertEqual(closed, ['shutdown'])

    def test_deadline_is_rechecked_after_message_validation(self):
        clock = [0.0]
        validate = outbound._exact_message
        def late_validation(raw, value):
            validate(raw, value)
            clock[0] = 46.0
        with patch.object(outbound.gmail, 'monotonic', side_effect=lambda: clock[0]), \
             patch.object(outbound, '_exact_message', side_effect=late_validation):
            self.assertFalse(self.transport(Adapter(imap=IMAP())).verify(intent())['verified'])

    def test_verify_guard_stop_between_size_and_body_prevents_body_read(self):
        imap = IMAP()
        native = imap.uid
        active = [True]
        def stop_after_size(operation, *args):
            result = native(operation, *args)
            if operation == 'fetch' and args[-1] == '(UID RFC822.SIZE)':
                active[0] = False
            return result
        imap.uid = stop_after_size
        transport = outbound.GmailTransport(profile_home=HOME, approved_profile_home=HOME,
            guard=lambda: active[0], adapter_factory=lambda: Adapter(imap=imap))
        self.assertFalse(transport.verify(intent())['verified'])
        self.assertFalse(any(c[0] == 'fetch' and 'BODY.PEEK' in c[-1] for c in imap.calls))

    def test_injected_connection_factories_receive_only_pinned_parameters(self):
        smtp, imap = SMTP(), IMAP()
        parameters = []
        def smtp_factory(**kwargs):
            parameters.append(('smtp', kwargs))
            return smtp
        def conn_factory(**kwargs):
            parameters.append(('imap', kwargs))
            return imap
        adapter = Adapter()
        transport = self.transport(adapter, smtp_factory=smtp_factory, conn_factory=conn_factory)
        self.assertTrue(transport.send(intent())['accepted'])
        self.assertTrue(transport.verify(intent())['verified'])
        self.assertEqual(adapter.calls, [])
        self.assertEqual(parameters, [
            ('smtp', dict(host='smtp.gmail.com', port=587, security='starttls', tls_verify=True)),
            ('imap', dict(host='imap.gmail.com', port=993, security='tls', tls_verify=True))])

    def test_verify_exact_sent_only_quoted_wire_readonly_peek_and_flags(self):
        imap = IMAP()
        adapter = Adapter(imap=imap)
        result = self.transport(adapter).verify(intent())
        self.assertIs(result['verified'], True)
        quoted = '"' + imap.mailbox.replace('\\', '\\\\').replace('"', '\\"') + '"'
        self.assertEqual([c for c in imap.calls if c[0] == 'select'], [('select', quoted, True)])
        self.assertEqual([c for c in imap.calls if c[0] == 'search'],
                         [('search', None, '(HEADER Message-ID "<followup-1@gmail.com>")')])
        fetches = [c for c in imap.calls if c[0] == 'fetch']
        self.assertTrue(any('BODY.PEEK[]<0.' in c[-1] for c in fetches))
        self.assertFalse(any('BODY[' in c[-1] and 'PEEK' not in c[-1] for c in fetches))
        self.assertEqual(imap.flags, b'\\Seen flagged')
        self.assertTrue(result['flags_preserved'])
        self.assertFalse(adapter.smtp.calls)
        self.assertNotIn('body', result)
        self.assertNotIn('Xin chào', str(result))
        self.assertLess(len(str(result)), 1000)

    def native_fakes(self, adapter, calls, *, resolved=HOME, enabled=True):
        modules = {}
        for name in ['hermes_constants', 'hermes_cli', 'hermes_cli.send_cmd',
                     'gateway', 'gateway.config', 'plugins', 'plugins.platforms',
                     'plugins.platforms.email', 'plugins.platforms.email.adapter']:
            modules[name] = ModuleType(name)
        modules['hermes_constants'].get_hermes_home = lambda: resolved
        modules['hermes_cli.send_cmd']._load_hermes_env = lambda: calls.append('preload')
        modules['gateway.config'].Platform = SimpleNamespace(EMAIL='email')
        def load(*, strict):
            calls.append(('config', strict))
            return SimpleNamespace(platforms={'email': SimpleNamespace(enabled=enabled)})
        modules['gateway.config'].load_gateway_config = load
        def construct(config):
            calls.append('adapter')
            return adapter
        modules['plugins.platforms.email.adapter'].EmailAdapter = construct
        return patch.dict(sys.modules, modules)

    def test_default_factory_is_lazy_supported_preload_and_strict_config(self):
        adapter = Adapter(imap=IMAP())
        calls = []
        with self.native_fakes(adapter, calls):
            transport = outbound.GmailTransport(profile_home=HOME, approved_profile_home=HOME,
                                                guard=lambda: True)
            self.assertEqual(calls, [])
            self.assertTrue(transport.send(intent())['accepted'])
            self.assertEqual(calls, ['preload', ('config', True), 'adapter'])
            calls.clear()
            self.assertTrue(transport.verify(intent())['verified'])
            self.assertEqual(calls, ['preload', ('config', True), 'adapter'])

    def test_default_factory_native_profile_mismatch_blocks_preload(self):
        calls = []
        with self.native_fakes(Adapter(), calls, resolved=HOME / 'wrong'):
            transport = outbound.GmailTransport(profile_home=HOME, approved_profile_home=HOME,
                                                guard=lambda: True)
            self.assertFalse(transport.send(intent())['accepted'])
            self.assertEqual(calls, [])

    def test_failed_smtp_login_never_sends(self):
        adapter = Adapter()
        adapter.smtp.login = lambda account, password: (535, b'private rejection')
        result = self.transport(adapter).send(intent())
        self.assertFalse(result['accepted'])
        self.assertFalse(result['attempted'])
        self.assertFalse(any(c[0] == 'send' for c in adapter.smtp.calls))
        self.assertNotIn('private', str(result))

    def test_unknown_send_is_single_attempt_and_cleanup_failure_closes(self):
        adapter = Adapter()
        sends = []
        def unknown(message, *, from_addr, to_addrs):
            sends.append(message)
            raise TimeoutError('synthetic-test-only SECRET body and provider response')
        def broken_quit():
            raise OSError('private')
        adapter.smtp.send_message = unknown
        adapter.smtp.quit = broken_quit
        result = self.transport(adapter).send(intent())
        self.assertFalse(result['accepted'])
        self.assertTrue(result['unknown'])
        self.assertTrue(result['attempted'])
        self.assertEqual(len(sends), 1)
        self.assertIn(('close',), adapter.smtp.calls)
        self.assertNotIn('SECRET', str(result))
        self.assertEqual(adapter.calls, ['smtp'])

    def test_serialized_long_unicode_subject_and_references_roundtrip_exactly(self):
        value = intent(subject='Re: ' + 'xác nhận phạm vi ' * 10,
                       body='Xin chào.\n' * 200,
                       references='<pitch-1@gmail.com> <' + 'a' * 90 + '@example.com> <reply-1@example.com>')
        value['subject'] = value['subject'].rstrip()
        adapter = Adapter()
        self.assertTrue(self.transport(adapter).send(value)['accepted'])
        sent = next(c[1] for c in adapter.smtp.calls if c[0] == 'send')
        raw = sent.as_bytes()
        headers, body = raw.split(b'\r\n\r\n', 1)
        self.assertLessEqual(max(map(len, headers.splitlines())), 998)
        self.assertLessEqual(max(map(len, body.splitlines())), 76)
        parsed = BytesParser(policy=policy.default).parsebytes(raw)
        self.assertEqual(str(parsed['Subject']), value['subject'])
        self.assertEqual(str(parsed['References']), value['references'])
        self.assertEqual(parsed.get_content(), value['body'])
        self.assertTrue(self.transport(Adapter(imap=IMAP(raw))).verify(value)['verified'])

    def test_serialization_mismatch_blocks_adapter_and_send(self):
        reached = []
        transport = outbound.GmailTransport(profile_home=HOME, approved_profile_home=HOME,
            guard=lambda: True, adapter_factory=lambda: reached.append('adapter'))
        with patch.object(EmailMessage, 'as_bytes', return_value=sent_message(intent(subject='wrong')).as_bytes()):
            result = transport.send(intent())
        self.assertFalse(result['accepted'])
        self.assertFalse(result['attempted'])
        self.assertEqual(result['error'], 'sent_header_mismatch')
        self.assertEqual(reached, [])

    def test_send_exact_headers_body_and_sole_envelope_recipient(self):
        adapter = Adapter()
        original = intent()
        result = self.transport(adapter).send(original)
        self.assertIs(result['accepted'], True)
        sends = [c for c in adapter.smtp.calls if c[0] == 'send']
        self.assertEqual(len(sends), 1)
        _, message, sender, recipients = sends[0]
        self.assertEqual((sender, recipients), (ACCOUNT, ['buyer@example.com']))
        parsed = BytesParser(policy=policy.default).parsebytes(message.as_bytes(policy=policy.SMTP))
        for header, field in [('From', 'account'), ('To', 'recipient'), ('Subject', 'subject'),
                              ('Message-ID', 'message_id'), ('In-Reply-To', 'in_reply_to'),
                              ('References', 'references')]:
            self.assertEqual(str(parsed[header]), original[field])
        self.assertEqual(parsed['Auto-Submitted'], 'auto-replied')
        self.assertEqual(parsed.get_content(), original['body'])
        self.assertFalse(parsed.is_multipart())
        self.assertEqual(parsed.get_all('Cc', []), [])
        self.assertEqual(parsed.get_all('Bcc', []), [])
        self.assertNotIn('body', result)
        self.assertNotIn('synthetic-test-only', str(result))


if __name__ == '__main__':
    unittest.main()
