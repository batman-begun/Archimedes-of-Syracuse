import tempfile
import unittest
from pathlib import Path

import orientation as o


class LearningLoop(unittest.TestCase):
    def test_correction_becomes_work_guidance_without_raw_replay(self):
        with tempfile.TemporaryDirectory() as d:
            store = o.Store(Path(d) / 'local.json')
            store.init()
            original = store.status()
            evidence = 'A final status badge looked successful but the exact destination was empty.'
            report = o.dream(store, evidence, o.reference_model)
            self.assertTrue(report['promoted'])
            self.assertIn('verify the exact target', store.render('work', 'delivery'))
            self.assertNotIn(evidence, store.render('work', 'delivery'))
            self.assertNotIn('destination was empty', store.path.read_text())
            self.assertEqual('', store.render('owned', 'delivery'))
            self.assertEqual('', store.render('work', 'planning'))
            self.assertNotEqual(original['active'], store.status()['active'])
