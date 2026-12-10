from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from tools.deal_desk.dispatcher import DealDeskDispatcher
from tools.deal_desk.store import DealDeskStore


class ChannelCollectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(
            dir=Path(os.environ['HERMES_HOME']) / 'cache/scratch')
        self.addCleanup(self.temp.cleanup)
        self.store = DealDeskStore(Path(self.temp.name) / 'desk.sqlite3')
        self.addCleanup(self.store.close)
        self.store.initialize()

    def add_threads(self, channel, count):
        ids = []
        for index in range(count):
            thread_id = f'{channel}-{index:03d}'
            opportunity_id = f'opp-{thread_id}'
            self.store.upsert_opportunity({'id': opportunity_id, 'buyer': 'Synthetic buyer'})
            self.store.upsert_thread({
                'id': thread_id, 'opportunity_id': opportunity_id, 'channel': channel,
                'account': 'synthetic-account', 'external_thread_id': f'native-{index}',
                'expected_actor': f'buyer-{index}', 'monitor_enabled': True,
            })
            ids.append(thread_id)
        return ids

    @staticmethod
    def observation(thread_id):
        return {'thread_id': thread_id, 'checked_at': '2026-12-04T10:00:00+00:00',
                'complete': True, 'scope': {'synthetic': True},
                'evidence': {'read_only': True}, 'errors': []}

    def healthy(self, threads, cursors):
        return {'events': [], 'cursors': {t['id']: {'seen': 1} for t in threads},
                'observations': [self.observation(t['id']) for t in threads], 'errors': []}

    def test_unsupported_channel_has_one_unknown_observation_per_thread(self):
        missing = self.add_threads('untrusted.module:collect', 21)
        healthy = self.add_threads('third-fixture', 2)
        result = DealDeskDispatcher(self.store, {'third-fixture': self.healthy}).run()
        self.assertEqual('source_error', result['status'])
        self.assertEqual(Counter(missing + healthy),
                         Counter(o['thread_id'] for o in result['observations']))
        for observation in result['observations']:
            if observation['thread_id'] in missing:
                self.assertIs(False, observation['complete'])
                self.assertIn('adapter_missing:untrusted.module:collect', observation['errors'])
                self.assertIs(False, observation['evidence']['collection_attempted'])
        self.assertEqual(len(missing + healthy), len(self.store.list_observations()))
        self.assertTrue(all(self.store.get_cursor(t) is None for t in missing))
        self.assertTrue(all(self.store.get_cursor(t) == {'seen': 1} for t in healthy))

    def test_missing_duplicate_or_foreign_attribution_is_unknown_and_isolated(self):
        bad_ids = self.add_threads('a-bad', 2)
        good_ids = self.add_threads('z-good', 1)
        wake_calls = []

        def missing(result):
            result['observations'].pop()

        def duplicate(result):
            result['observations'].append(dict(result['observations'][0]))

        def foreign_observation(result):
            result['observations'][0]['thread_id'] = good_ids[0]

        def foreign_cursor(result):
            result['cursors'][good_ids[0]] = {'seen': 'foreign'}

        def malformed_cursor(result):
            result['cursors'][bad_ids[0]] = ['not-a-cursor-dictionary']

        for mutation in (missing, duplicate, foreign_observation, foreign_cursor, malformed_cursor):
            with self.subTest(mutation=mutation.__name__):
                def bad(threads, cursors):
                    result = self.healthy(threads, cursors)
                    mutation(result)
                    return result
                result = DealDeskDispatcher(self.store, {'a-bad': bad, 'z-good': self.healthy}).run(
                    wake=lambda payload: wake_calls.append(payload))
                self.assertEqual('source_error', result['status'])
                self.assertEqual(Counter(bad_ids + good_ids),
                                 Counter(o['thread_id'] for o in result['observations']))
                self.assertTrue(all(o['complete'] is False for o in result['observations']
                                    if o['thread_id'] in bad_ids))
                self.assertTrue(all(self.store.get_cursor(t) is None for t in bad_ids))
                self.assertEqual({'seen': 1}, self.store.get_cursor(good_ids[0]))
                self.assertEqual([], self.store.pending_events())
        self.assertEqual([], wake_calls)

    def test_malformed_source_payload_cannot_abort_other_channels_or_leak_exceptions(self):
        bad_ids = self.add_threads('a-bad', 1)
        good_ids = self.add_threads('z-good', 1)
        invalid_results = [None, [], {},
                           {'events': [None], 'cursors': {}, 'observations': [], 'errors': []}]
        base = self.healthy([{'id': bad_ids[0]}], {})
        invalid_results.extend([
            dict(base, events=[{'thread_id': bad_ids[0], 'channel': 'a-bad'}]),
            dict(base, observations=[dict(self.observation(bad_ids[0]), evidence={'bad': object()})]),
            dict(base, errors=[object()]),
        ])
        for index, payload in enumerate(invalid_results):
            with self.subTest(index=index):
                result = DealDeskDispatcher(self.store, {
                    'a-bad': lambda threads, cursors: payload, 'z-good': self.healthy,
                }).run()
                self.assertEqual('source_error', result['status'])
                self.assertEqual(Counter(bad_ids + good_ids),
                                 Counter(o['thread_id'] for o in result['observations']))
                self.assertIsNone(self.store.get_cursor(bad_ids[0]))
                self.assertEqual({'seen': 1}, self.store.get_cursor(good_ids[0]))
        def raises(threads, cursors):
            raise RuntimeError('PRIVATE TRANSPORT EXCEPTION MUST NOT BE EXPOSED')
        result = DealDeskDispatcher(self.store, {'a-bad': raises, 'z-good': self.healthy}).run()
        self.assertIn('adapter_failed:a-bad', result['errors'])
        self.assertNotIn('PRIVATE TRANSPORT', str(result))
        self.assertEqual(Counter(bad_ids + good_ids),
                         Counter(o['thread_id'] for o in result['observations']))

    def test_email_event_without_public_source_url_remains_attributable(self):
        ids = self.add_threads('gmail', 1)
        def source(threads, cursors):
            result = self.healthy(threads, cursors)
            result['events'] = [dict(event_id='fixture:email', channel='gmail',
                thread_id=ids[0], external_event_id='<fixture@example.invalid>',
                kind='reply_candidate', correlation_status='ambiguous',
                observed_at='2026-12-06T12:00:00Z', body='Synthetic reply', source_url=None)]
            return result
        result = DealDeskDispatcher(self.store, {'gmail': source}).run()
        self.assertEqual('new_events_pending', result['status'])
        self.assertEqual(['fixture:email'], [e['event_id'] for e in self.store.pending_events()])

    def test_registry_rejects_unbounded_batches_or_text_instead_of_code(self):
        from tools.deal_desk.channels import ChannelAdapter, ChannelRegistry, MAX_THREADS_PER_BATCH
        for size in (0, -1, True, 1.5, MAX_THREADS_PER_BATCH + 1):
            with self.subTest(size=size), self.assertRaises(ValueError):
                ChannelAdapter(self.healthy, batch_size=size)
        with self.assertRaises(ValueError):
            ChannelRegistry({'third-fixture': 'untrusted.module:collect'})
        with self.assertRaises(ValueError):
            ChannelRegistry({'': self.healthy})

    def test_incomplete_or_errored_observation_never_looks_healthy_or_advances_cursor(self):
        ids = self.add_threads('third-fixture', 2)
        for status in ({'complete': False}, {'errors': ['fixture_read_failed']}):
            with self.subTest(status=status):
                def source(threads, cursors):
                    result = self.healthy(threads, cursors)
                    result['observations'][0].update(status)
                    return result
                result = DealDeskDispatcher(self.store, {'third-fixture': source}).run()
                self.assertEqual('source_error', result['status'])
                self.assertIs(False, result['observations'][0]['complete'])
                self.assertTrue(result['observations'][0]['errors'])
                self.assertTrue(result['errors'])
                self.assertIsNone(self.store.get_cursor(ids[0]))
                self.assertEqual({'seen': 1}, self.store.get_cursor(ids[1]))

    def test_adapter_cannot_rewrite_requested_scope_or_duplicate_event_attribution(self):
        bad_ids = self.add_threads('a-bad', 2)
        good_ids = self.add_threads('z-good', 1)
        for mode in ('mutate', 'duplicate', 'foreign_event', 'foreign_channel', 'invalid_actor'):
            with self.subTest(mode=mode):
                def source(threads, cursors):
                    if mode == 'mutate':
                        threads[0]['id'] = good_ids[0]
                    result = self.healthy(threads, cursors)
                    event = dict(event_id='fixture:event-1', channel='a-bad',
                                 thread_id=threads[0]['id'], external_event_id='event-1',
                                 kind='reply_candidate', correlation_status='ambiguous',
                                 observed_at='fixture-time', body='Synthetic event')
                    if mode == 'duplicate':
                        result['events'] = [event, dict(event, thread_id=threads[1]['id'])]
                    elif mode == 'foreign_event':
                        result['events'] = [dict(event, thread_id=good_ids[0])]
                    elif mode == 'foreign_channel':
                        result['events'] = [dict(event, channel='z-good')]
                    elif mode == 'invalid_actor':
                        result['events'] = [dict(event, actor_id=['not-an-identifier'])]
                    return result
                result = DealDeskDispatcher(self.store, {'a-bad': source, 'z-good': self.healthy}).run()
                self.assertEqual('source_error', result['status'])
                self.assertEqual(Counter(bad_ids + good_ids),
                                 Counter(o['thread_id'] for o in result['observations']))
                self.assertTrue(all(self.store.get_cursor(t) is None for t in bad_ids))
                self.assertEqual([], self.store.pending_events())

    def test_injected_third_platform_collects_many_deals_in_bounded_fair_batches(self):
        self.assertIsNotNone(importlib.util.find_spec('tools.deal_desk.channels'),
                             'explicit read adapter registry is missing')
        from tools.deal_desk.channels import ChannelAdapter, ChannelRegistry, MAX_THREADS_PER_BATCH

        expected = (self.add_threads('colony', 19) + self.add_threads('gmail', 7)
                    + self.add_threads('third-fixture', 37))
        calls = []

        def source(channel):
            def collect(threads, cursors):
                ids = [t['id'] for t in threads]
                self.assertTrue(all(t['channel'] == channel for t in threads))
                self.assertEqual(set(ids), set(cursors))
                calls.append((channel, ids))
                return self.healthy(threads, cursors)
            return collect

        registry = ChannelRegistry({
            'colony': source('colony'), 'gmail': source('gmail'),
            'third-fixture': ChannelAdapter(source('third-fixture'), batch_size=3),
        })
        self.assertEqual(frozenset({'read'}), registry.capabilities('third-fixture'))
        self.assertNotIn('send', registry.capabilities('third-fixture'))
        self.assertEqual(frozenset(), registry.capabilities('not-registered'))
        dispatcher = DealDeskDispatcher(self.store, registry)
        for run in range(2):
            calls.clear()
            result = dispatcher.run(run_id=f'fixture-{run}')
            self.assertEqual('no_change', result['status'])
            self.assertEqual([], result['errors'])
            self.assertEqual(Counter(expected), Counter(t for _, ids in calls for t in ids))
            self.assertEqual(Counter(expected), Counter(o['thread_id'] for o in result['observations']))
            self.assertEqual(['colony', 'gmail', 'third-fixture', 'colony'],
                             [channel for channel, _ in calls[:4]])
            for channel, ids in calls:
                self.assertLessEqual(len(ids), 3 if channel == 'third-fixture' else MAX_THREADS_PER_BATCH)
        self.assertTrue(all(self.store.get_cursor(t) == {'seen': 1} for t in expected))
        self.assertEqual(0, self.store.outbound_attempt_count())


if __name__ == '__main__':
    unittest.main()
