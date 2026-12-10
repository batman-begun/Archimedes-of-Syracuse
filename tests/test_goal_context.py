"""Regression tests for the founder's GOAL #1 context handoff."""
from pathlib import Path
import importlib.util
import os
import tempfile
import subprocess
import sys
import unittest


def load_plugin():
    path = Path(os.environ.get("ARCHIMEDES_TEST_PLUGIN", ROOT / "integrations/hermes-goal-context/__init__.py"))
    if not path.is_file():
        raise AssertionError("A profile-scoped goal context adapter is required")
    spec = importlib.util.spec_from_file_location("archimedes_goal_context_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

ROOT = Path(__file__).resolve().parents[1]
GOAL = ROOT / "profiles/archimedes/goals/GOAL_1/GOAL_1_MAKE_MONEY.md"


class GoalRecordTests(unittest.TestCase):
    def test_origin_snapshot_preserves_the_three_layers_and_benchmark(self):
        self.assertTrue(GOAL.is_file(), "A dedicated canonical goal record is required")
        text = GOAL.read_text(encoding="utf-8")
        for required in ("ARCHIMEDES-GOAL-1", "Revision: 1", "Philosophy", "Reality", "Manipulation", "limitless, but limit-awareness"):
            with self.subTest(required=required):
                self.assertIn(required, text)
        self.assertEqual(text.count("<!-- BEGIN GOAL BRIEF -->"), 1)
        self.assertEqual(text.count("<!-- END GOAL BRIEF -->"), 1)


class GoalAdapterTests(unittest.TestCase):
    def test_adapter_registers_one_bounded_section_for_main_and_child(self):
        plugin = load_plugin()
        registered = []

        class Context:
            def register_system_prompt_section(self, section_id, renderer, **kwargs):
                registered.append((section_id, renderer, kwargs))

        plugin.register(Context())
        registered = [entry for entry in registered if entry[0] == "archimedes.goal1"]
        self.assertEqual(len(registered), 1)
        self.assertEqual(registered[0][0], "archimedes.goal1")
        self.assertEqual(registered[0][2]["max_chars"], 4000)
        for platform in ("cli", "subagent"):
            text = plugin.render_goal({"profile_name": "archimedes", "platform": platform}, goal_path=GOAL)
            self.assertIn("ARCHIMEDES-GOAL-1", text)
            self.assertIn("SHA-256:", text)
            self.assertIn("Manipulation", text)
            self.assertLessEqual(len(text), 3900)

    def test_adapter_never_injects_archimedes_policy_into_another_profile(self):
        plugin = load_plugin()
        for profile in ("default", "other", ""):
            with self.subTest(profile=profile):
                self.assertEqual(plugin.render_goal({"profile_name": profile}, goal_path=GOAL), "")

    def test_bad_source_is_reported_instead_of_silently_omitted_or_truncated(self):
        plugin = load_plugin()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "goal.md"
            fixtures = (None, "no brief markers", GOAL.read_text(encoding="utf-8").replace("Purpose:", "x" * 5000 + "Purpose:"))
            for fixture in fixtures:
                with self.subTest(fixture="missing" if fixture is None else len(fixture)):
                    if fixture is not None:
                        path.write_text(fixture, encoding="utf-8")
                    try:
                        result = plugin.render_goal({"profile_name": "archimedes"}, goal_path=path)
                    except Exception as exc:
                        self.fail(f"Source failure must produce an explicit context warning, not {type(exc).__name__}")
                    self.assertIn("ARCHIMEDES_GOAL_CONTEXT_UNAVAILABLE", result)
                    self.assertNotIn("2500U", result)

    def test_portable_export_matches_the_automatically_injected_brief(self):
        path = Path(os.environ.get("ARCHIMEDES_TEST_PLUGIN", ROOT / "integrations/hermes-goal-context/__init__.py"))
        result = subprocess.run([sys.executable, str(path), "--export", "--goal-file", str(GOAL)], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), load_plugin().build_context(GOAL))


if __name__ == "__main__":
    unittest.main()
