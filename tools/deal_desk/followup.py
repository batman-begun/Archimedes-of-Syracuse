"""Durable reply-driven V4 queue. Importing this module performs no I/O.

The caller owns the supplied pipeline connection and explicitly initializes this
additive schema. A disposition never acknowledges an event or completes a deal.
The guard must return True (exceptions/other values deny). Transport is injected;
its verifier must independently read back the exact Sent artifact. No retry path
exists for a reserved intent, including a crash before transmission.
"""
from __future__ import annotations

from contextlib import contextmanager
from email.message import Message
import json
import math
import re
import time
from typing import Any
import uuid

from .gmail_adapter import ACCOUNT, _ADDRESS, _SUPPRESSION_HEADERS, _single_message_id


_GRANT_KEYS = {'version', 'id', 'state', 'expires_at', 'max_total_attempts',
               'max_attempts_per_buyer', 'allowed_threads'}
_SCOPE_KEYS = {'opportunity_id', 'account', 'recipient', 'external_thread_id', 'subject', 'expires_at'}


def _text(value, limit=512):
    return isinstance(value, str) and 0 < len(value) <= limit and all(ord(c) >= 32 and ord(c) != 127 for c in value)


def _epoch(value):
    return type(value) in (int, float) and math.isfinite(value)


def _grant_failure(grant, thread, now):
    if (not isinstance(grant, dict) or set(grant) != _GRANT_KEYS
            or type(grant['version']) is not int or grant['version'] != 1
            or not _text(grant['id']) or grant['state'] != 'ACTIVE'
            or type(grant['max_total_attempts']) is not int or grant['max_total_attempts'] != 5
            or type(grant['max_attempts_per_buyer']) is not int or grant['max_attempts_per_buyer'] != 1
            or not _epoch(now) or not _epoch(grant['expires_at']) or now >= grant['expires_at']):
        return 'grant_invalid_or_expired'
    scopes = grant['allowed_threads']
    if not isinstance(scopes, dict) or not 1 <= len(scopes) <= 5:
        return 'grant_allowlist_invalid'
    for local_id, scope in scopes.items():
        if (not _text(local_id) or not isinstance(scope, dict) or set(scope) != _SCOPE_KEYS
                or not _text(scope['opportunity_id']) or scope['account'] != ACCOUNT
                or not _text(scope['recipient'], 254) or _ADDRESS.fullmatch(scope['recipient']) is None
                or _single_message_id(scope['external_thread_id']) is None
                or not _text(scope['subject'], 900) or not _epoch(scope['expires_at'])
                or scope['expires_at'] > grant['expires_at']):
            return 'grant_thread_invalid_or_expired'
    scope = scopes.get(thread.get('id'))
    if scope is not None and now >= scope['expires_at']:
        return 'grant_thread_invalid_or_expired'
    if (scope is None or thread.get('channel') != 'gmail' or thread.get('monitor_enabled') not in (True, 1)
            or any(thread.get(key) != scope[target] for key, target in (
                ('opportunity_id', 'opportunity_id'), ('account', 'account'),
                ('expected_actor', 'recipient'), ('external_thread_id', 'external_thread_id')))):
        return 'grant_thread_mismatch'
    metadata = thread.get('metadata', {})
    if not isinstance(metadata, dict):
        return 'thread_metadata_invalid'
    record = metadata.get('record', {})
    if not isinstance(record, dict):
        return 'thread_metadata_invalid'
    subjects = [v for v in (thread.get('subject'), metadata.get('subject'), record.get('subject')) if v is not None]
    if any(value != scope['subject'] for value in subjects):
        return 'original_subject_mismatch'
    return ''


_NO_REPLY = ('noreply', 'no-reply', 'no_reply', 'donotreply', 'do-not-reply',
             'mailer-daemon', 'postmaster', 'bounce', 'notifications@', 'automated@',
             'auto-confirm', 'auto-reply', 'automailer')
_OPT_OUT = re.compile(r"\b(?:unsubscribe|opt[ -]?out|stop (?:emailing|contacting)|"
                      r"(?:do not|don't|don’t|no longer) (?:email|contact|send)|"
                      r"remove me|no (?:more|further) (?:emails?|contact))\b", re.I)


def _inbound_failure(event, thread):
    headers = event.get('evidence')
    actor = thread.get('expected_actor')
    if (event.get('channel') != 'gmail' or event.get('kind') != 'reply_candidate'
            or event.get('correlation_status') != 'matched'
            or not isinstance(actor, str) or event.get('actor_id') != actor
            or thread.get('account') != ACCOUNT or thread.get('channel') != 'gmail'
            or event.get('thread_id') != thread.get('id')):
        return 'inbound_scope_mismatch'
    if not isinstance(headers, dict):
        return 'headers_missing'
    if (headers.get('from') != [actor] or headers.get('to') != [ACCOUNT]
            or headers.get('cc') != [] or headers.get('dsn') is not None
            or headers.get('parent_message_id') != thread.get('external_thread_id')
            or _single_message_id(event.get('external_event_id')) is None
            or headers.get('message_id_exact') != event.get('external_event_id')):
        return 'inbound_headers_mismatch'
    if any(marker in actor.lower() for marker in _NO_REPLY):
        return 'automated_sender'
    all_headers = headers.get('suppression_headers')
    if (not isinstance(all_headers, dict) or set(all_headers) != set(_SUPPRESSION_HEADERS)
            or any(not isinstance(values, list) or len(values) > 1
                   or any(not isinstance(value, str) for value in values)
                   for values in all_headers.values())):
        return 'automated_or_list'
    if (all_headers['auto_submitted'] not in ([], ['no'])
            or any(value.lower() in ('bulk', 'list', 'junk') for value in all_headers['precedence'])
            or any(all_headers[key] for key in ('list_id', 'list_unsubscribe', 'x_auto_response_suppress'))):
        return 'automated_or_list'
    if (headers.get('auto_submitted') not in (None, '', 'no')
            or str(headers.get('precedence', '')).lower() in ('bulk', 'list', 'junk')
            or any(headers.get(key) for key in ('list_id', 'list_unsubscribe', 'x_auto_response_suppress'))):
        return 'automated_or_list'
    subject, body = headers.get('subject'), event.get('body')
    if not isinstance(subject, str) or not isinstance(body, str) or not body.strip():
        return 'inbound_content_invalid'
    if re.search(r'\b(?:automatic reply|auto[- ]?reply|out of (?:the )?office|delivery status|undeliverable)\b', subject, re.I):
        return 'automated_subject'
    if _OPT_OUT.search(body) or _OPT_OUT.search(subject):
        return 'opt_out'
    results = headers.get('authentication_results')
    if not isinstance(results, list) or not results or any(not isinstance(v, str) for v in results):
        return 'authentication_unknown'
    try:
        from .email_auth import _verify_sender_authentication
        message = Message()
        for value in results:
            message['Authentication-Results'] = value
        authenticated, _ = _verify_sender_authentication(message, actor, authserv_id='mx.google.com')
    except Exception:
        return 'authentication_unavailable'
    return '' if authenticated else 'authentication_unverified'


TEMPLATES = {
    'acknowledge_review': (
        'I am the Archimedes AI agent. Thank you for your reply. I have received '
        'it for review; any substantive questions or commercial terms remain open. '
        'This acknowledgment is not acceptance of an order, price, scope, deadline, or contract.'
    ),
    'decline': (
        'I am the Archimedes AI agent. Thank you for considering the proposal. '
        'I must respectfully decline to proceed with this opportunity. This message '
        'is not acceptance of an order, price, scope, deadline, or contract.'
    ),
    'request_scope': (
        'I am the Archimedes AI agent. Thank you for your reply. Could you clarify '
        'the essential scope, acceptance criteria, payment process, and whether '
        'AI-led work is eligible? This is a clarification request only, not '
        'acceptance of an order, price, scope, deadline, or contract.'
    ),
}


def _json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def _index(records, key):
    if not isinstance(records, list):
        raise ValueError('followup_list_required')
    result = {}
    for record in records:
        if not isinstance(record, dict) or not _text(record.get(key), 2048) or record[key] in result:
            raise ValueError('followup_record_invalid_or_duplicate')
        result[record[key]] = record
    return result


def _require_guard(guard):
    try:
        active = guard() if callable(guard) else False
    except Exception:
        raise RuntimeError('followup_guard_denied') from None
    if active is not True:
        raise RuntimeError('followup_guard_denied')


class FollowupQueue:
    def __init__(self, connection, *, clock=time.time):
        self.connection = connection
        self.clock = clock

    @contextmanager
    def _transaction(self):
        if self.connection.in_transaction:
            raise RuntimeError('followup_transaction_already_open')
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.connection.commit()
        except BaseException:
            self.connection.rollback()
            raise

    def initialize(self):
        """CREATE only; do not migrate or commit another caller's transaction."""
        with self._transaction():
            self.connection.execute('''CREATE TABLE IF NOT EXISTS followup_queue (
                event_id TEXT PRIMARY KEY,
                action TEXT NOT NULL,
                draft TEXT NOT NULL,
                reason TEXT NOT NULL,
                status TEXT NOT NULL,
                failure_reason TEXT NOT NULL DEFAULT '',
                event_json TEXT NOT NULL,
                thread_json TEXT NOT NULL,
                grant_json TEXT NOT NULL,
                buyer_key TEXT NOT NULL,
                intent_json TEXT,
                attempted_at REAL,
                receipt_json TEXT NOT NULL DEFAULT '{}'
            )''')
            self.connection.execute('''CREATE UNIQUE INDEX IF NOT EXISTS followup_buyer_attempt
                ON followup_queue(buyer_key) WHERE attempted_at IS NOT NULL''')

    def apply_disposition(self, *, events, threads, decisions, grant, guard):
        by_event = _index(events, 'event_id')
        by_thread = _index(threads, 'id')
        by_decision = _index(decisions, 'event_id')
        for decision in by_decision.values():
            if (set(decision) != {'event_id', 'action', 'draft', 'reason'}
                    or not isinstance(decision['action'], str)
                    or decision['action'] not in {'acknowledge_review', 'request_scope', 'decline', 'review_only'}
                    or not isinstance(decision['draft'], str) or len(decision['draft']) > 32768
                    or not isinstance(decision['reason'], str) or len(decision['reason']) > 8192
                    or decision['event_id'] not in by_event
                    or by_event[decision['event_id']].get('thread_id') not in by_thread):
                raise ValueError('followup_decision_invalid')
        with self._transaction():
            _require_guard(guard)
            for decision in decisions:
                event = by_event[decision['event_id']]
                thread = by_thread[event['thread_id']]
                grant_failure = _grant_failure(grant, thread, self.clock())
                failure = grant_failure or (_inbound_failure(event, thread) if decision['action'] in TEMPLATES else '')
                status = 'ready' if decision['action'] in TEMPLATES and not failure else 'review_only'
                self.connection.execute('''INSERT OR IGNORE INTO followup_queue
                    (event_id,action,draft,reason,status,failure_reason,event_json,thread_json,grant_json,buyer_key)
                    VALUES (?,?,?,?,?,?,?,?,?,?)''',
                    (decision['event_id'], decision['action'], decision['draft'], decision['reason'],
                     status, failure, _json(event), _json(thread), _json(grant if not grant_failure else None),
                     str(thread.get('expected_actor') or '').lower()))
            _require_guard(guard)
        return self.review_queue()

    def _live_failure(self, row, grant, guard, eligible=None):
        try:
            _require_guard(guard)
        except RuntimeError:
            return 'guard_denied'
        cursor = self.connection.execute('SELECT * FROM threads WHERE id=?', (row['thread']['id'],))
        raw = cursor.fetchone()
        if raw is None:
            return 'thread_missing'
        thread = dict(zip((field[0] for field in cursor.description), raw))
        thread['metadata'] = json.loads(thread.pop('metadata_json'))
        if eligible is not None:
            try:
                if eligible(thread) is not True:
                    return 'thread_ineligible'
            except Exception:
                return 'thread_ineligible'
        failure = _grant_failure(grant, thread, self.clock())
        if failure:
            return failure
        if grant != row['grant']:
            return 'grant_changed'
        return _inbound_failure(row['event'], thread)

    def _mark(self, event_id, status, failure='', receipt=None):
        self.connection.execute('''UPDATE followup_queue
            SET status=?,failure_reason=?,receipt_json=? WHERE event_id=?''',
            (status, failure, _json(receipt or {}), event_id))

    def drain(self, *, grant, guard, transport, eligible=None):
        """Admit eligible(current_thread) is True; bind factories/real transports
        to the selected live fence. A denied unreserved row remains durable.
        """
        attempts = 0
        for row in self.review_queue():
            if attempts >= 1:
                break
            if row['status'] != 'ready':
                continue
            with self._transaction():
                # Another drainer may have consumed this row after our snapshot.
                current = self.connection.execute('SELECT status FROM followup_queue WHERE event_id=?',
                                                  (row['event_id'],)).fetchone()
                if current is None or current[0] != 'ready':
                    continue
                failure = self._live_failure(row, grant, guard, eligible)
                if failure == 'thread_ineligible':
                    continue
                if not failure:
                    total, buyer = self.connection.execute('''SELECT COUNT(*),
                        COALESCE(SUM(CASE WHEN buyer_key=? THEN 1 ELSE 0 END),0)
                        FROM followup_queue WHERE attempted_at IS NOT NULL''', (row['buyer_key'],)).fetchone()
                    if total >= 5 or buyer >= 1:
                        failure = 'attempt_budget_exhausted'
                if failure:
                    self._mark(row['event_id'], 'review_only', failure)
                    continue
                event, thread = row['event'], row['thread']
                scope = grant['allowed_threads'][thread['id']]
                intent = {
                    'event_id': row['event_id'], 'opportunity_id': thread['opportunity_id'],
                    'thread_id': thread['id'], 'account': scope['account'],
                    'recipient': scope['recipient'], 'subject': 'Re: ' + scope['subject'],
                    'body': TEMPLATES[row['action']],
                    'message_id': '<' + uuid.uuid4().hex + '@' + scope['account'].split('@')[1] + '>',
                    'in_reply_to': event['external_event_id'],
                    'references': scope['external_thread_id'] + ' ' + event['external_event_id'],
                }
                self.connection.execute('''UPDATE followup_queue
                    SET status='reserved',intent_json=?,attempted_at=?
                    WHERE event_id=? AND status='ready' AND attempted_at IS NULL''',
                    (_json(intent), self.clock(), row['event_id']))
            # Reservation is now durable. Stop here consumes it without network.
            attempts += 1
            failure = self._live_failure(row, grant, guard, eligible)
            if failure:
                with self._transaction():
                    self._mark(row['event_id'], 'reconcile', failure)
                continue
            receipt = {}
            failure = ''
            selected_row = row
            def selected_guard():
                return not self._live_failure(selected_row, grant, guard, eligible)

            active_transport: Any = transport
            try:
                from .outbound import GmailTransport
                if callable(transport):
                    active_transport = transport(selected_guard)
                if isinstance(active_transport, GmailTransport):
                    active_transport = active_transport.with_guard(selected_guard)
                receipt['send'] = active_transport.send(dict(intent))
            except Exception:
                failure = 'send_exception_unknown_outcome'
                receipt['send'] = {'accepted': None, 'error': 'send_exception'}
            if not failure:
                try:
                    receipt['verification'] = active_transport.verify(dict(intent))
                except Exception:
                    failure = 'verification_exception'
                    receipt['verification'] = {'verified': None, 'error': 'verification_exception'}
            send, verification = receipt.get('send'), receipt.get('verification')
            verified = (isinstance(send, dict) and send.get('accepted') is True
                        and isinstance(verification, dict) and verification.get('verified') is True)
            if not verified and not failure:
                failure = 'send_or_verification_unproven'
            try:
                _json(receipt)
            except (ValueError, TypeError):
                receipt = {'error': 'receipt_not_json_serializable'}
                verified, failure = False, 'receipt_invalid'
            with self._transaction():
                self._mark(row['event_id'], 'verified' if verified else 'reconcile', failure, receipt)
        return self.review_queue()

    def review_queue(self):
        cursor = self.connection.execute('SELECT * FROM followup_queue ORDER BY event_id')
        names = [field[0] for field in cursor.description]
        rows = [dict(zip(names, row)) for row in cursor.fetchall()]
        for row in rows:
            for key in ('receipt', 'event', 'thread', 'grant', 'intent'):
                raw = row.pop(key + '_json')
                row[key] = json.loads(raw) if raw is not None else None
        return rows
