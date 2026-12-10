from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.deal_desk.runtime import RuntimeControl, RuntimeDenied
from tools.deal_desk.store import DealDeskStore


class ScheduledTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=os.environ['TMPDIR'])
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.control = RuntimeControl(self.root / 'control.sqlite3', clock=lambda: 1000)
        self.control.initialize(job_id='job-1', expires_at=2000, max_polls=5,
                                max_model_admissions=4)
        self.control.transition('ACTIVE')
        self.store = DealDeskStore(self.root / 'pipeline.sqlite3')
        self.addCleanup(self.store.close)
        self.store.initialize()
        self.store.upsert_opportunity({'id': 'opp', 'buyer': 'Fixture', 'stage': 'contacted'})
        self.store.upsert_thread({'id': 't', 'opportunity_id': 'opp', 'channel': 'colony',
                                 'account': 'example-agent', 'external_thread_id': 'fixture',
                                 'monitor_enabled': True})

    def source(self, threads, cursors):
        return {'events': [], 'cursors': {'t': {'seen': []}},
                'observations': [{'thread_id': 't', 'checked_at': '2026-12-04T00:00:00Z',
                                  'scope': {}, 'complete': True}], 'errors': []}

    def test_poll_is_stable_without_repeated_model_admission(self):
        from tools.deal_desk.scheduled import poll_once
        first = poll_once(self.control, self.store, {'colony': self.source},
                          execution_id='e1', readback=lambda *a: None)
        second = poll_once(self.control, self.store, {'colony': self.source},
                           execution_id='e2', readback=lambda *a: None)
        self.assertEqual(first, second)
        self.assertEqual(json.loads(first)['status'], 'healthy_empty')
        self.assertEqual(self.control.snapshot()['model_admissions'], 1)
        self.assertIsNone(self.control.snapshot()['owner'])

    def test_stop_during_real_pipeline_transaction_rolls_back_observation_and_cursor(self):
        from tools.deal_desk.scheduled import poll_once
        self.store.connection.create_function('stop_control', 0,
                                              lambda: self.control.transition('STOPPED'))
        self.store.connection.execute('CREATE TRIGGER stop_write AFTER INSERT ON observations '
                                      'BEGIN SELECT stop_control(); END')
        with self.assertRaises(RuntimeDenied):
            poll_once(self.control, self.store, {'colony': self.source},
                      execution_id='e1', readback=lambda *a: None)
        self.assertEqual(self.store.list_observations(), [])
        self.assertIsNone(self.store.get_cursor('t'))
        self.assertEqual(self.control.snapshot()['state'], 'STOPPED')

    def test_stopped_control_never_calls_source(self):
        from tools.deal_desk.scheduled import poll_once
        self.control.transition('STOPPED')
        calls = []
        with self.assertRaises(RuntimeDenied):
            poll_once(self.control, self.store, {'colony': lambda *a: calls.append(a)},
                      execution_id='e1', readback=lambda *a: None)
        self.assertEqual(calls, [])
        self.assertEqual(self.store.list_dispatch_runs(), [])

    def test_failed_ack_retries_durable_pending_without_a_new_source_event(self):
        from tools.deal_desk.scheduled import poll_once
        def source(threads, cursors):
            result = self.source(threads, cursors)
            if cursors['t'] is None:
                result['events'] = [{'event_id': 'fixture:reply', 'channel': 'colony',
                                     'external_event_id': 'reply', 'thread_id': 't',
                                     'body': 'SYNTHETIC TEST ONLY', 'kind': 'reply_candidate',
                                     'correlation_status': 'ambiguous',
                                     'observed_at': '2026-12-04T00:00:00Z'}]
            return result
        first = json.loads(poll_once(self.control, self.store, {'colony': source},
                                    execution_id='e1', readback=lambda *a: None))
        second = json.loads(poll_once(self.control, self.store, {'colony': source},
                                     execution_id='e2', readback=lambda *a: None))
        self.assertEqual(first['batch']['generation'], 1)
        self.assertEqual(second['batch']['generation'], 2)
        self.assertEqual(first['batch']['nonce'], second['batch']['nonce'])
        self.assertEqual(len(self.store.pending_events()), 1)
        with self.assertRaises(RuntimeDenied):
            poll_once(self.control, self.store, {'colony': source},
                      execution_id='e3', readback=lambda *a: None)
        self.assertEqual(self.control.snapshot()['state'], 'PAUSED')
        self.assertEqual(len(self.store.pending_events()), 1)

    def test_native_execution_lookup_rejects_manual_and_ambiguous_runs(self):
        from tools.deal_desk.scheduled import current_execution
        (self.root / 'cron').mkdir()
        c = sqlite3.connect(self.root / 'cron/executions.db')
        self.addCleanup(c.close)
        c.execute('CREATE TABLE executions (id TEXT,job_id TEXT,status TEXT,source TEXT,'
                  'scheduled_instant TEXT,started_at TEXT)')
        c.execute("INSERT INTO executions VALUES ('e1','job-1','running','manual','due','now')")
        c.commit()
        with self.assertRaises(RuntimeDenied):
            current_execution(self.root, 'job-1')
        c.execute("UPDATE executions SET source='builtin'")
        c.commit()
        self.assertEqual(current_execution(self.root, 'job-1'), 'e1')
        c.execute("INSERT INTO executions VALUES ('e2','job-1','running','builtin','due','now')")
        c.commit()
        with self.assertRaises(RuntimeDenied):
            current_execution(self.root, 'job-1')


if __name__ == '__main__':
    unittest.main()
