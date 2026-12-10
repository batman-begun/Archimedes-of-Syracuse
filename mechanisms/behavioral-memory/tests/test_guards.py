import tempfile
import unittest
from pathlib import Path

import orientation as o


class Guardrails(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = o.Store(Path(self.tmp.name) / 'state.json')
        self.store.init()
        self.note = 'A badge said success but the exact destination was empty.'

    def test_reject_unknown_policy_id(self):
        with self.assertRaisesRegex(ValueError, 'invalid nomination'):
            o.dream(self.store, self.note, lambda *a: 'Change permission')
        self.assertEqual([], self.store.status()['active'])

    def test_mid_evaluation_stop_wins(self):
        def engine(kind, text, guidance):
            if kind == 'decide':
                self.store.control('stop')
            return o.reference_model(kind, text, guidance)
        self.assertEqual('state_changed', o.dream(self.store, self.note, engine)['result'])
        self.assertFalse(self.store.status()['enabled'])
        self.assertEqual([], self.store.status()['active'])

    def test_no_score_gain_keeps_baseline(self):
        def engine(kind, text, guidance):
            return o.reference_model(kind, text, guidance or 'always right')
        self.assertEqual('not_improved', o.dream(self.store, self.note, engine)['result'])
        self.assertEqual([], self.store.status()['active'])

    def test_regression_on_exception_rejects(self):
        def engine(kind, text, guidance):
            if kind == 'decide' and guidance and text == o.CASES['VERIFY'][1][0]:
                return 'B'
            return o.reference_model(kind, text, guidance)
        report = o.dream(self.store, self.note, engine)
        self.assertEqual([0], report['gained'])
        self.assertEqual([1], report['regressed'])
        self.assertFalse(report['promoted'])

    def test_rollback_does_not_turn_on_a_stopped_store(self):
        self.assertTrue(o.dream(self.store, self.note, o.reference_model)['promoted'])
        self.store.control('stop')
        state = self.store.control('rollback')
        self.assertFalse(state['enabled'])
        self.assertEqual([], state['active'])
        self.assertEqual('', self.store.render('work', 'delivery'))

    def test_invalid_state_fails_closed(self):
        self.store.path.write_text('{"active":["ARBITRARY"]}')
        self.assertEqual('', self.store.render('work', 'delivery'))

    def test_shadow_reports_but_never_applies(self):
        self.assertEqual('would_promote', o.dream(self.store, self.note, o.reference_model, apply=False)['result'])
        self.assertEqual([], self.store.status()['active'])

    def test_forget_removes_active_and_rollback_in_one_step(self):
        o.dream(self.store, self.note, o.reference_model)
        cleared = self.store.control('clear')
        self.assertFalse(cleared['enabled'])
        self.assertEqual([], cleared['active'])
        self.assertIsNone(cleared['previous'])
        with self.assertRaises(ValueError):
            self.store.control('rollback')
