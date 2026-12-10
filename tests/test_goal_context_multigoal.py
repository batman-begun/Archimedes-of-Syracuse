"""Public context registration contract for all three profile goals."""
import unittest
import os
import tempfile
from pathlib import Path
from test_goal_context import load_plugin
import test_goal_context_r1 as r1_fixtures


class MultiGoalContextTests(unittest.TestCase):
    def test_startup_registers_all_three_independently_bounded_goals(self):
        registered = []
        class Context:
            def register_system_prompt_section(self, section_id, renderer, **kwargs):
                registered.append((section_id, renderer, kwargs))
        load_plugin().register(Context())
        self.assertEqual({r[0] for r in registered},
                         {'archimedes.goal1', 'archimedes.goal2', 'archimedes.goal3'})
        self.assertEqual(len(registered), 3)
        self.assertTrue(all(r[2]['max_chars'] <= 4000 for r in registered))
        import tempfile
        from pathlib import Path
        from hashlib import sha256
        for number in (2, 3):
            renderer = next(r[1] for r in registered if r[0] == f'archimedes.goal{number}')
            with tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / 'goal.md'
                path.write_text(f'Record: ARCHIMEDES-GOAL-{number}\nRevision: 1\n<!-- BEGIN GOAL BRIEF -->\nRecord ARCHIMEDES-GOAL-{number}, revision 1.\nOrientation, not an assignment.\n<!-- END GOAL BRIEF -->\n')
                text = renderer({'profile_name': 'archimedes'}, goal_path=path)
                self.assertIn(f'ARCHIMEDES-GOAL-{number}', text)
                self.assertIn(sha256(path.read_bytes()).hexdigest(), text)


    def test_portable_export_can_select_each_goal_or_all_without_changing_default_g1(self):
        fixture = r1_fixtures.DefaultLookupTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        for selection, required in [('2', [2]), ('3', [3]), ('all', [1, 2, 3])]:
            result = fixture.export('--goal', selection)
            self.assertEqual(result.returncode, 0, result.stderr)
            for number in required:
                self.assertIn(f'ARCHIMEDES-GOAL-{number}', result.stdout)
            self.assertNotIn('CONTEXT_UNAVAILABLE', result.stdout)


    def test_additional_goals_are_profile_scoped_and_fail_visibly_without_truncation(self):
        import tempfile
        from pathlib import Path
        plugin = load_plugin()
        for number in (2, 3):
            for other in ('default', 'other', ''):
                self.assertEqual(plugin.render_additional_goal({'profile_name': other}, goal_number=number), '')
            with tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / 'goal.md'
                for content in (None, 'no markers', '<!-- BEGIN GOAL BRIEF -->\nARCHIMEDES-GOAL-99, revision 1.\n<!-- END GOAL BRIEF -->',
                                f'<!-- BEGIN GOAL BRIEF -->\nARCHIMEDES-GOAL-{number}, revision 1.\n' + 'x' * 2700 + '\n<!-- END GOAL BRIEF -->'):
                    if content is not None:
                        path.write_text(content)
                    text = plugin.render_additional_goal({'profile_name': 'archimedes'}, goal_number=number, goal_path=path)
                    self.assertTrue(text.startswith(f'ARCHIMEDES_GOAL{number}_CONTEXT_UNAVAILABLE'))
                    self.assertNotIn('x' * 100, text)
                path.write_bytes(b'\xff\xfe')
                self.assertIn('CONTEXT_UNAVAILABLE', plugin.render_additional_goal({'profile_name': 'archimedes'}, goal_number=number, goal_path=path))

    def test_isolated_profile_sources_are_complete_and_discoverable(self):
        fixture = r1_fixtures.DefaultLookupTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        for _, renderer, _ in fixture.callbacks():
            text = renderer({'profile_name': 'archimedes'})
            self.assertNotIn('CONTEXT_UNAVAILABLE', text)
            self.assertIn('goals/work/', text)
            self.assertIn('goals/README.md', text)

    def test_all_export_refuses_a_single_source_override(self):
        import subprocess
        import sys
        from pathlib import Path
        path = Path(os.environ.get('ARCHIMEDES_TEST_PLUGIN', Path(__file__).resolve().parents[1] / 'integrations/hermes-goal-context/__init__.py'))
        result = subprocess.run([sys.executable, str(path), '--export', '--goal', 'all', '--goal-file', 'dummy'], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')

if __name__ == '__main__':
    unittest.main()
