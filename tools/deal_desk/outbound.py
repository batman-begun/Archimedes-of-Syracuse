"""Single-attempt, profile-fenced Gmail outbound and exact Sent reconciliation.

The caller owns durable intent journaling, per-buyer authorization and dedupe.
Never call send again after an unknown outcome; verify is a separate read-only
operation. A parent process must enforce the 130s hard worker deadline.
"""
from __future__ import annotations

from contextlib import suppress
from email import policy
from email.message import EmailMessage
import hashlib
import os
from pathlib import Path
import re
from typing import cast

from . import gmail_adapter as gmail

ACCOUNT = gmail.ACCOUNT
FIELDS = frozenset(('event_id', 'opportunity_id', 'thread_id', 'account', 'recipient',
                    'subject', 'body', 'message_id', 'in_reply_to', 'references'))


class _Denied(Exception):
    pass


def _validate(value):
    if type(value) is not dict or set(value) != FIELDS or any(type(v) is not str for v in value.values()):
        raise _Denied('intent_invalid')
    value = dict(value)
    for field in FIELDS - {'body'}:
        if not value[field] or any(ord(c) < 32 or ord(c) == 127 for c in value[field]):
            raise _Denied('intent_invalid')
    for field in ('event_id', 'opportunity_id', 'thread_id'):
        if len(value[field].encode('utf-8')) > 256 or any(c.isspace() for c in value[field]):
            raise _Denied('intent_invalid')
    if value['account'] != ACCOUNT:
        raise _Denied('intent_invalid')
    address = value['recipient']
    if (len(address) > 254 or gmail._ADDRESS.fullmatch(address) is None
            or address.casefold() == ACCOUNT):
        raise _Denied('intent_invalid')
    if len(value['subject'].encode('utf-8')) > 512 or value['subject'] != value['subject'].strip():
        raise _Denied('intent_invalid')
    for field in ('message_id', 'in_reply_to'):
        if gmail._single_message_id(value[field]) is None:
            raise _Denied('intent_invalid')
    refs = value['references'].split(' ')
    if (len(value['references']) > 4096 or len(refs) > 20
            or any(gmail._single_message_id(ref) is None for ref in refs)
            or len(set(refs)) != len(refs) or refs[-1] != value['in_reply_to']
            or value['message_id'] in refs):
        raise _Denied('intent_invalid')
    body = value['body']
    if (not body or len(body.encode('utf-8')) > 32768
            or any((ord(c) < 32 and c not in '\n\t') or ord(c) == 127 for c in body)):
        raise _Denied('intent_invalid')
    return value


def _exact_message(raw, intent):
    headers = re.split(rb'\r?\n\r?\n', raw, maxsplit=1)
    if len(headers) != 2 or len(headers[0]) > gmail.MAX_HEADER_BYTES:
        raise _Denied('sent_content_mismatch')
    message = cast(EmailMessage, gmail._parse(raw))
    if (message.defects or message.is_multipart() or message.get_content_type() != 'text/plain'
            or message.get_content_disposition() is not None or message.get_filename() is not None):
        raise _Denied('sent_content_mismatch')
    if (str(message.get('MIME-Version', '')) != '1.0'
            or len(message.get_all('Content-Type', [])) != 1
            or message.get_content_charset() != 'utf-8'
            or any(key not in ('text/plain', 'charset') for key, _ in (message.get_params() or []))):
        raise _Denied('sent_content_mismatch')
    for header in message.keys():
        if header.lower() in {'cc', 'bcc', 'reply-to', 'sender'} or header.lower().startswith('resent-'):
            raise _Denied('sent_header_mismatch')
    for header, expected in [('From', intent['account']), ('To', intent['recipient']),
                             ('Subject', intent['subject']), ('Message-ID', intent['message_id']),
                             ('In-Reply-To', intent['in_reply_to']), ('References', intent['references']),
                             ('Auto-Submitted', 'auto-replied')]:
        values = message.get_all(header, [])
        if len(values) != 1 or getattr(values[0], 'defects', ()) or str(values[0]) != expected:
            raise _Denied('sent_header_mismatch')
    for header in ('Content-Type', 'Content-Transfer-Encoding', 'MIME-Version'):
        if len(message.get_all(header, [])) > 1:
            raise _Denied('sent_content_mismatch')
    # No trimming: an additional/missing newline or character is a mismatch.
    if message.get_content() != intent['body'] or message.defects:
        raise _Denied('sent_body_mismatch')


def _sent_mailbox(connection):
    response = connection.list()
    if (not gmail._status_ok(response) or len(response) != 2
            or not isinstance(response[1], (tuple, list)) or len(response[1]) > 128
            or any(not isinstance(row, bytes) for row in response[1])
            or sum(map(len, response[1])) > 32768):
        raise _Denied('sent_discovery_failed')
    sent = []
    for row in response[1]:
        if any(c < 32 or c == 127 for c in row):
            raise _Denied('sent_discovery_failed')
        parsed = gmail._mailbox_name(row)
        if parsed is None:
            raise _Denied('sent_discovery_failed')
        flags, mailbox = parsed
        if '\\sent' in flags:
            if ('\\noselect' in flags or not mailbox or len(mailbox) > 512
                    or not mailbox.isascii() or any(ord(c) < 32 or ord(c) == 127 for c in mailbox)):
                raise _Denied('sent_discovery_failed')
            sent.append(mailbox)
    if len(sent) != 1:
        raise _Denied('sent_discovery_failed')
    return sent[0]


def _search_uid(connection, message_id):
    response = connection.uid('search', None, f'(HEADER Message-ID {gmail._quoted_message_id(message_id)})')
    if (not gmail._status_ok(response) or len(response) != 2
            or not isinstance(response[1], (tuple, list)) or len(response[1]) != 1
            or not isinstance(response[1][0], bytes) or len(response[1][0]) > 128):
        raise _Denied('sent_search_failed')
    values = response[1][0].split()
    # A substring SEARCH hit is not proof. Ambiguous/multiple hits fail closed;
    # never scan other messages/mailboxes or retry in this transport.
    if len(values) != 1 or re.fullmatch(rb'[1-9][0-9]{0,9}', values[0]) is None:
        raise _Denied('sent_not_unique')
    uid = int(values[0])
    if uid > 4294967295:
        raise _Denied('sent_search_failed')
    return uid


def _flags(connection, uid):
    response = connection.uid('fetch', str(uid), '(UID FLAGS)')
    if (not gmail._status_ok(response) or len(response) != 2
            or not isinstance(response[1], (tuple, list))
            or any(not isinstance(row, bytes) for row in response[1])
            or sum(map(len, response[1])) > 2048):
        raise _Denied('sent_flags_failed')
    data = b' '.join(response[1])
    uids = gmail._FETCH_UID.findall(data)
    flags = gmail._FETCH_FLAGS.findall(data)
    if len(uids) != 1 or int(uids[0]) != uid or len(flags) != 1:
        raise _Denied('sent_flags_failed')
    return frozenset(flags[0].decode('ascii', 'strict').split())


class _ReadConnection(gmail._BoundedConnection):
    """Recheck the live fence for each command, including size-to-PEEK gaps."""
    def __init__(self, connection, budget, gate):
        super().__init__(connection, budget)
        self.gate = gate

    def _call(self, name, *args, **kwargs):
        if name != 'logout':
            self.gate(self.budget)
        result = super()._call(name, *args, **kwargs)
        if name != 'logout':
            self.gate(self.budget)
        return result


def _release_imap(connection, budget, gate):
    # Always operate on the underlying handle. shutdown() is local socket/file
    # teardown, NOT IMAP CLOSE (which may expunge). Never LOGOUT after expiry.
    raw = connection.connection if isinstance(connection, _ReadConnection) else connection
    try:
        gate(budget)
        budget.timeout(raw)
        raw.logout()
        return
    except Exception:
        pass
    with suppress(Exception):
        raw.shutdown()


class GmailTransport:
    """Frozen intent values are strings; references is canonical space-joined IDs.

    guard() must return exactly True. Injected adapter_factory() returns an
    unconnected adapter; conn_factory/smtp_factory receive host, port, security,
    tls_verify and return unlogged-in handles. Injection never bypasses gates.
    Default SMTP permits only verified STARTTLS:587 or implicit TLS:465; IMAP
    requires verified implicit TLS:993. No lifecycle or provider retry helper.
    """
    def __init__(self, *, profile_home, approved_profile_home, guard,
                 adapter_factory=None, conn_factory=None, smtp_factory=None):
        self.profile_home = profile_home
        self.approved_profile_home = approved_profile_home
        self.guard = guard
        self.adapter_factory = adapter_factory
        self.conn_factory = conn_factory
        self.smtp_factory = smtp_factory

    def with_guard(self, extra_guard):
        """Return a nonmutating binding; neither live fence may be bypassed."""
        def composed_guard():
            return self.guard() is True and extra_guard() is True

        return GmailTransport(profile_home=self.profile_home,
                              approved_profile_home=self.approved_profile_home,
                              guard=composed_guard, adapter_factory=self.adapter_factory,
                              conn_factory=self.conn_factory, smtp_factory=self.smtp_factory)

    def _gate(self, budget):
        budget.check()
        try:
            env = os.environ.get('HERMES_HOME')
            if (not env or self.approved_profile_home is None
                    or Path(self.profile_home).expanduser().resolve() != Path(self.approved_profile_home).expanduser().resolve()
                    or Path(env).expanduser().resolve() != Path(self.approved_profile_home).expanduser().resolve()):
                raise _Denied('profile_scope_rejected')
        except _Denied:
            raise
        except Exception:
            raise _Denied('profile_scope_rejected') from None
        try:
            if self.guard() is not True:
                raise _Denied('guard_rejected')
        except Exception:
            raise _Denied('guard_rejected') from None
        budget.check()

    def _adapter(self, budget):
        self._gate(budget)
        adapter = self._default_adapter(budget) if self.adapter_factory is None else self.adapter_factory()
        self._check_adapter(adapter)
        self._gate(budget)
        return adapter

    def _default_adapter(self, budget):
        """The only credential/config consumer; never run during construction.

        No direct files, env credentials, connect(), poller or native send helper.
        The trusted wrapper's independent pin must also match native resolution.
        """
        self._gate(budget)
        from hermes_constants import get_hermes_home
        if Path(get_hermes_home()).resolve() != Path(self.approved_profile_home).expanduser().resolve():
            raise _Denied('profile_scope_rejected')
        from hermes_cli.send_cmd import _load_hermes_env
        from gateway.config import Platform, load_gateway_config
        from plugins.platforms.email.adapter import EmailAdapter

        self._gate(budget)
        _load_hermes_env()
        self._gate(budget)
        config = load_gateway_config(strict=True)
        platform = config.platforms.get(Platform.EMAIL)
        if platform is None or platform.enabled is not True:
            raise _Denied('email_not_configured')
        self._gate(budget)
        return EmailAdapter(platform)

    def _connect(self, adapter, kind, budget):
        self._gate(budget)
        self._check_adapter(adapter)
        factory = self.smtp_factory if kind == 'smtp' else self.conn_factory
        if factory is None:
            return getattr(adapter, '_connect_' + kind)()
        return factory(host=getattr(adapter, '_' + kind + '_host'),
                       port=getattr(adapter, '_' + kind + '_port'),
                       security=getattr(adapter, '_' + kind + '_security'),
                       tls_verify=True)

    @staticmethod
    def _check_adapter(adapter):
        if (adapter._address != ACCOUNT or type(adapter._password) is not str or not adapter._password
                or adapter._imap_host != 'imap.gmail.com'
                or adapter._smtp_host != 'smtp.gmail.com'
                or adapter._imap_security != 'tls' or adapter._imap_port != 993
                or adapter._imap_tls_verify is not True or adapter._smtp_tls_verify is not True
                or (adapter._smtp_port, adapter._smtp_security) not in ((587, 'starttls'), (465, 'tls'))):
            raise _Denied('email_scope_rejected')

    def verify(self, intent):
        connection = None
        budget = gmail._Budget()
        try:
            intent = _validate(intent)
            self._gate(budget)
            adapter = self._adapter(budget)
            connection = self._connect(adapter, 'imap', budget)
            self._gate(budget)
            self._check_adapter(adapter)
            budget.timeout(connection)
            if not gmail._status_ok(connection.login(adapter._address, adapter._password)):
                raise _Denied('imap_login_failed')
            connection = _ReadConnection(connection, budget, self._gate)
            self._gate(budget)
            mailbox = _sent_mailbox(connection)
            self._gate(budget)
            validity = gmail._select_readonly(connection, mailbox)
            self._gate(budget)
            uid = _search_uid(connection, intent['message_id'])
            self._gate(budget)
            before = _flags(connection, uid)
            raw, flags = gmail._fetch(connection, uid, '')
            after = _flags(connection, uid)
            if flags is None or before != frozenset(flags.split()) or before != after:
                raise _Denied('sent_flags_changed')
            _exact_message(raw, intent)
            self._gate(budget)
            return {'verified': True, 'message_id': intent['message_id'],
                    'uid': uid, 'uidvalidity': validity, 'flags_preserved': True,
                    'raw_sha256': hashlib.sha256(raw).hexdigest()}
        except _Denied as exc:
            return {'verified': False, 'error': str(exc)}
        except Exception:
            return {'verified': False, 'error': 'verify_failed'}
        finally:
            if connection is not None:
                _release_imap(connection, budget, self._gate)

    def send(self, intent):
        smtp = None
        attempted = False
        budget = gmail._Budget()
        try:
            intent = _validate(intent)
            self._gate(budget)
            message = EmailMessage(policy=policy.SMTP)
            for header, field in [('From', 'account'), ('To', 'recipient'), ('Subject', 'subject'),
                                  ('Message-ID', 'message_id'), ('In-Reply-To', 'in_reply_to'),
                                  ('References', 'references')]:
                message[header] = intent[field]
            message['Auto-Submitted'] = 'auto-replied'
            message.set_content(intent['body'].encode('utf-8'), maintype='text', subtype='plain', cte='base64')
            message.set_param('charset', 'utf-8')
            # Older email generators lose spaces while folding long Unicode
            # subjects at 78 columns. Use the RFC 5322 header limit after the
            # body is encoded, retaining its MIME base64 limit of 76 columns.
            message.policy = policy.SMTP.clone(max_line_length=998)
            _exact_message(message.as_bytes(), intent)
            adapter = self._adapter(budget)
            smtp = self._connect(adapter, 'smtp', budget)
            self._gate(budget)
            self._check_adapter(adapter)
            budget.timeout(smtp)
            login = smtp.login(adapter._address, adapter._password)
            if not isinstance(login, tuple) or len(login) != 2 or login[0] not in (235, 503):
                raise _Denied('smtp_login_failed')
            budget.timeout(smtp)
            self._gate(budget)
            attempted = True
            refused = smtp.send_message(message, from_addr=ACCOUNT, to_addrs=[intent['recipient']])
            if refused != {}:
                raise _Denied('smtp_rejected')
            return {'accepted': True, 'attempted': True, 'message_id': intent['message_id'],
                    'body_sha256': hashlib.sha256(intent['body'].encode('utf-8')).hexdigest()}
        except _Denied as exc:
            return {'accepted': False, 'attempted': attempted, 'unknown': attempted, 'error': str(exc)}
        except Exception:
            return {'accepted': False, 'attempted': attempted, 'unknown': attempted, 'error': 'send_failed'}
        finally:
            if smtp is not None:
                try:
                    self._gate(budget)
                    budget.timeout(smtp)
                    smtp.quit()
                except Exception:
                    with suppress(Exception):
                        smtp.close()
