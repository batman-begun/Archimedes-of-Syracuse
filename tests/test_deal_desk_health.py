"""Health reads never advance a cursor, expire a run or revive a schedule."""
import hashlib
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path


class HealthTests(unittest.TestCase):
    def test_stale_unknown_and_healthy_empty_are_distinct_without_writes(self):
        from tools.deal_desk.health import inspect_health
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as temp:
            home = Path(temp) / 'archimedes'
            desk = home / 'goals/GOAL_1/deal-desk'
            deployment = desk / 'runtime-v4'
            deployment.mkdir(parents=True)
            (home / 'cron').mkdir()
            control = deployment / 'control.sqlite3'
            with closing(sqlite3.connect(control)) as db:
                db.execute('CREATE TABLE control(data TEXT)')
                db.execute('INSERT INTO control VALUES(?)', (json.dumps(dict(state='ACTIVE',
                    expires_at=2000, job_id='fixture', polls=3, model_admissions=1)),))
                db.commit()
            pipeline = desk / 'pipeline.sqlite3'
            with closing(sqlite3.connect(pipeline)) as db:
                db.executescript('CREATE TABLE threads(id TEXT,channel TEXT,monitor_enabled INTEGER);'
                    'CREATE TABLE observations(id INTEGER,thread_id TEXT,checked_at TEXT,complete INTEGER,'
                    'errors_json TEXT,evidence_json TEXT); CREATE TABLE events(status TEXT);'
                    'CREATE TABLE followup_queue(status TEXT,attempted_at REAL);')
                db.executemany('INSERT INTO threads VALUES(?,?,1)', [('a', 'gmail'), ('b', 'colony'), ('c','third')])
                db.executemany('INSERT INTO observations VALUES(?,?,?,?,?,?)', [
                    (1,'a','1970-01-01T00:16:40Z',0,'["imap_connect_failed"]','{}'),
                    (2,'b','1970-01-01T00:49:50Z',1,'[]','{}')])
                db.commit()
            (home / 'cron/jobs.json').write_text(json.dumps({'jobs':[dict(id='fixture',state='paused',enabled=False)]}))
            before = {p:hashlib.sha256(p.read_bytes()).hexdigest() for p in (pipeline,control)}
            result = inspect_health(home, approved_home=home, now=3000, stale_after=600)
            self.assertEqual('EXPIRED', result['effective_state'])
            self.assertEqual('ACTIVE', result['stored_state'])
            self.assertEqual('degraded', result['source_health'])
            self.assertEqual(1, result['channels']['gmail']['stale'])
            self.assertEqual(1, result['channels']['colony']['fresh_complete'])
            self.assertEqual(1, result['channels']['third']['never_checked'])
            self.assertEqual(before, {p:hashlib.sha256(p.read_bytes()).hexdigest() for p in before})
            with self.assertRaises(ValueError):
                inspect_health(home, approved_home=Path(temp)/'other'/'archimedes', now=3000)

    def test_untrusted_observation_diagnostics_are_not_echoed(self):
        from tools.deal_desk.health import summarize_sources
        result = summarize_sources([dict(channel='fixture',checked_at='NOT_A_DATE_SECRET',complete=0,
            errors_json='["PRIVATE_SECRET"]',evidence_json='{"source_health":{"phase":"PRIVATE_SECRET"}}')],
            now=3000, stale_after=600)
        self.assertNotIn('SECRET', json.dumps(result))
        self.assertEqual(1, result['fixture']['invalid_timestamp'])

if __name__ == '__main__':
    unittest.main()
