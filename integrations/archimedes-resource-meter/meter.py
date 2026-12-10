"""Metadata-only resource accounting. No price guesses, provider calls or prompt reads."""
import argparse
import hashlib
import json
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path


class Meter:
    def __init__(self, db):
        self.db = Path(db)

    def _connect(self):
        self.db.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db), timeout=1)
        os.chmod(self.db, 0o600)
        conn.execute('''CREATE TABLE IF NOT EXISTS attempts (
            key TEXT PRIMARY KEY, kind TEXT NOT NULL, session_hash TEXT,
            provider TEXT, model TEXT, aux_task TEXT, retry_count INTEGER,
            first_observed REAL NOT NULL, last_observed REAL NOT NULL,
            pre_seen INTEGER, post_seen INTEGER, status TEXT,
            usage_known INTEGER, prompt_tokens INTEGER, output_tokens INTEGER,
            cache_read_tokens INTEGER, cache_write_tokens INTEGER)''')
        conn.execute('CREATE TABLE IF NOT EXISTS diagnostics (reason TEXT PRIMARY KEY, count INTEGER)')
        # Only hashed logical scopes and enum replay markers; never request/error text.
        conn.execute('''CREATE TABLE IF NOT EXISTS attempt_scopes (
            attempt_key TEXT PRIMARY KEY, scope_hash TEXT NOT NULL, retryless_status TEXT)''')
        conn.execute('CREATE INDEX IF NOT EXISTS attempt_scopes_scope ON attempt_scopes(scope_hash)')
        return conn

    @staticmethod
    def _diagnose(conn, reason):
        conn.execute('INSERT INTO diagnostics VALUES (?,1) '
                     'ON CONFLICT(reason) DO UPDATE SET count=count+1', (reason,))

    def record(self, phase, kind, **payload):
        if phase not in ('pre', 'post', 'error') or kind not in ('main', 'auxiliary'):
            raise ValueError('invalid_event')
        request_id = payload.get('api_request_id')
        retry = payload.get('retry_count')
        retryless = retry is None  # Absent/null is unknown, not ordinal zero.
        if (not isinstance(request_id, str) or not request_id
                or (not retryless and (type(retry) is not int or retry < 0))):
            with closing(self._connect()) as conn:
                with conn:
                    self._diagnose(conn, 'unkeyed')
            return False
        session = str(payload.get('session_id') or '')
        scope = '\0'.join((kind, session, request_id))
        scope_hash = hashlib.sha256(scope.encode()).hexdigest()
        identity = scope + '\0' + (str(retry) if not retryless else 'unknown')
        key = hashlib.sha256(identity.encode()).hexdigest()
        session_hash = hashlib.sha256(session.encode()).hexdigest() if session else None
        usage = payload.get('usage') if phase == 'post' else None
        usage = usage if isinstance(usage, dict) else {}
        numbers = []
        for field in ('prompt_tokens', 'output_tokens', 'cache_read_tokens', 'cache_write_tokens'):
            value = usage.get(field)
            numbers.append(value if type(value) is int and value >= 0 else None)
        prompt, output, cache_read, cache_write = numbers
        usage_known = int(prompt is not None and output is not None)
        status = 'started' if phase == 'pre' else 'error' if phase == 'error' or payload.get('error') is not None else 'completed'
        labels = [str(payload.get(k) or '')[:160] for k in ('provider', 'model', 'aux_task')]
        now = time.time()
        with closing(self._connect()) as conn:
            conn.row_factory = sqlite3.Row
            with conn:
                # Serialize scope lookup, inference, replay binding and write across processes.
                conn.execute('BEGIN IMMEDIATE')
                rows = conn.execute('''SELECT a.key,a.retry_count,a.pre_seen,a.post_seen,
                    a.status,s.retryless_status FROM attempts a JOIN attempt_scopes s
                    ON s.attempt_key=a.key WHERE s.scope_hash=?''', (scope_hash,)).fetchall()
                chosen = None
                event = 'pre' if phase == 'pre' else 'error' if status == 'error' else 'post'
                if not retryless:
                    chosen = next((row for row in rows if row['retry_count'] == retry), None)
                    # A lone post-only unknown ordinal may acquire a later explicit pre.
                    if (chosen is None and phase == 'pre' and len(rows) == 1
                            and rows[0]['retry_count'] is None and not rows[0]['pre_seen']):
                        chosen = rows[0]
                elif rows:
                    if phase == 'pre':
                        chosen = rows[0] if len(rows) == 1 else None
                    else:
                        opened = [row for row in rows if row['pre_seen'] and not row['post_seen']]
                        if len(opened) == 1:
                            chosen = opened[0]
                        elif not opened:
                            if len(rows) == 1 and rows[0]['retry_count'] is None:
                                chosen = rows[0]  # Same unknown-ordinal logical hook record.
                            else:
                                # Reuse only an earlier inferred terminal binding of this status.
                                # A newly observed attempt invalidates these replay bindings below.
                                replay = [row for row in rows if row['retryless_status'] == status]
                                chosen = replay[0] if len(replay) == 1 else None
                    if chosen is None:
                        self._diagnose(conn, 'ambiguous_' + event + '_retry')
                        return False
                elif phase != 'pre':
                    # Retain post-only/error-only evidence without fabricating an ordinal.
                    self._diagnose(conn, 'unmatched_' + event + '_retry')
                if chosen is not None:
                    key = chosen['key']
                    if retryless:
                        retry = chosen['retry_count']
                marker = status if retryless and phase != 'pre' else None
                if chosen is None or marker is not None:
                    conn.execute('UPDATE attempt_scopes SET retryless_status=NULL WHERE scope_hash=?',
                                 (scope_hash,))
                conn.execute('''INSERT INTO attempts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(key) DO UPDATE SET
                    last_observed=excluded.last_observed,
                    retry_count=COALESCE(attempts.retry_count,excluded.retry_count),
                    pre_seen=MAX(attempts.pre_seen,excluded.pre_seen),
                    post_seen=MAX(attempts.post_seen,excluded.post_seen),
                    status=CASE
                        WHEN attempts.status='conflict' OR excluded.post_seen=0 THEN attempts.status
                        WHEN attempts.status IN ('completed','error') AND attempts.status<>excluded.status
                            THEN 'conflict'
                        ELSE excluded.status END,
                    usage_known=(COALESCE(excluded.prompt_tokens,attempts.prompt_tokens) IS NOT NULL
                                 AND COALESCE(excluded.output_tokens,attempts.output_tokens) IS NOT NULL),
                    prompt_tokens=COALESCE(excluded.prompt_tokens,attempts.prompt_tokens),
                    output_tokens=COALESCE(excluded.output_tokens,attempts.output_tokens),
                    cache_read_tokens=COALESCE(excluded.cache_read_tokens,attempts.cache_read_tokens),
                    cache_write_tokens=COALESCE(excluded.cache_write_tokens,attempts.cache_write_tokens)
                ''', (key, kind, session_hash, *labels, retry, now, now, int(phase == 'pre'),
                      int(phase != 'pre'), status, usage_known, prompt, output, cache_read, cache_write))
                conn.execute('''INSERT INTO attempt_scopes VALUES (?,?,?)
                    ON CONFLICT(attempt_key) DO UPDATE SET
                    retryless_status=COALESCE(excluded.retryless_status,attempt_scopes.retryless_status)''',
                             (key, scope_hash, marker))

    def summary(self):
        result = {'schema': 1, 'cost_amount': None, 'cost_status': 'UNKNOWN',
                  'billing_verified': False, 'coverage': 'observed hook attempts only; not an invoice or universal network counter',
                  'cache_provenance': 'host_normalized; raw provider field presence is not exposed',
                  'observed_attempt_records': 0, 'pre_observed': 0, 'completed_records': 0,
                  'error_records': 0, 'terminal_conflict_records': 0,
                  'inflight_or_unresolved_records': 0, 'usage_missing_records': 0,
                  'post_without_pre_records': 0, 'prompt_tokens_observed': None,
                  'output_tokens_observed': None, 'cache_read_tokens_normalized': None,
                  'cache_write_tokens_normalized': None, 'first_observed': None, 'last_observed': None,
                  'unkeyed_events': 0, 'by_kind': {}, 'correlation_diagnostics': {},
                  'retry_correlation_status': 'OBSERVED_HOOK_IDENTITIES_ONLY',
                  'retry_correlation_limits': 'logical hook records only; reused IDs/ordinals and native physical retry coverage remain unknown; same-status inferred terminal replays collapse until a new attempt is observed'}
        if not self.db.exists():
            return result
        fields = ('observed_attempt_records', 'pre_observed', 'completed_records', 'error_records',
                  'terminal_conflict_records', 'inflight_or_unresolved_records', 'usage_missing_records',
                  'post_without_pre_records',
                  'prompt_tokens_observed', 'output_tokens_observed', 'cache_read_tokens_normalized',
                  'cache_write_tokens_normalized', 'first_observed', 'last_observed')
        # Outcome buckets are disjoint: started, completed, error, or terminal conflict.
        select = '''COUNT(*), COALESCE(SUM(pre_seen),0),
            COALESCE(SUM(status='completed'),0), COALESCE(SUM(status='error'),0),
            COALESCE(SUM(status='conflict'),0),
            COALESCE(SUM(status='started'),0), COALESCE(SUM(usage_known=0),0),
            COALESCE(SUM(post_seen=1 AND pre_seen=0),0), SUM(prompt_tokens), SUM(output_tokens),
            SUM(cache_read_tokens), SUM(cache_write_tokens), MIN(first_observed), MAX(last_observed)'''
        uri = self.db.resolve().as_uri() + '?mode=ro'
        with closing(sqlite3.connect(uri, uri=True, timeout=1)) as conn:
            # Hold one read snapshot until closing, even if a writer commits.
            conn.execute('BEGIN')
            diagnostics = dict(conn.execute('SELECT reason,count FROM diagnostics'))
            result['unkeyed_events'] = diagnostics.pop('unkeyed', 0)
            result['correlation_diagnostics'] = diagnostics
            if diagnostics or result['unkeyed_events']:
                result['retry_correlation_status'] = 'DEGRADED'
            result.update(zip(fields, conn.execute('SELECT ' + select + ' FROM attempts').fetchone()))
            for row in conn.execute('SELECT kind,' + select + ' FROM attempts GROUP BY kind'):
                group = dict(zip(fields, row[1:]))
                group['attempt_records'] = group.pop('observed_attempt_records')
                result['by_kind'][row[0]] = group
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['status'])
    parser.add_argument('--db', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(Meter(args.db).summary(), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
