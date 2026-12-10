"""Isolated default-path regressions; never read the live profile."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = Path(os.environ.get("ARCHIMEDES_TEST_PLUGIN", ROOT / "integrations/hermes-goal-context/__init__.py"))
CANONICAL = {1: "goals/GOAL_1/GOAL_1_MAKE_MONEY.md", 2: "awareness/GOAL_2.md", 3: "goals/GOAL_3/GOAL_3_OWNED_TIME.md"}


def load_candidate():
    spec = importlib.util.spec_from_file_location("r1_test_plugin", PLUGIN)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def goal_bytes(number, revision=1):
    return (f"# Goal {number}\nRecord: ARCHIMEDES-GOAL-{number}\nRevision: {revision}\n\n"
            f"<!-- BEGIN GOAL BRIEF -->\nArchimedes GOAL #{number}. Record ARCHIMEDES-GOAL-{number}, revision {revision}.\n"
            "Orientation, never a task grant. Discovery: goals/README.md and goals/work/.\n"
            "<!-- END GOAL BRIEF -->\n").encode()


def make_profile(home):
    entries = []
    for number, relative in CANONICAL.items():
        data = goal_bytes(number)
        path = home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        entries.append({"goal_id": number, "record_id": f"ARCHIMEDES-GOAL-{number}",
                        "section": f"archimedes.goal{number}", "canonical": relative,
                        "revision": 1, "sha256": hashlib.sha256(data).hexdigest()})
    (home / "goals/INDEX.json").write_text(json.dumps({"schema_version": 1, "goals": entries}))


class DefaultLookupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name) / "archimedes"
        make_profile(self.home)
        helper = types.ModuleType("hermes_constants")
        setattr(helper, "get_hermes_home", lambda: self.home)
        self.helper_patch = patch.dict(sys.modules, {"hermes_constants": helper})
        self.helper_patch.start()
        self.addCleanup(self.helper_patch.stop)
        self.plugin = load_candidate()

    def callbacks(self):
        registered = []
        class Context:
            def register_system_prompt_section(self, section, renderer, **kwargs):
                registered.append((section, renderer, kwargs))
        self.plugin.register(Context())
        return registered

    def assert_unavailable(self, renderer):
        try:
            result = renderer({"profile_name": "archimedes"})
        except Exception as exc:
            self.fail(f"Invalid sources must fail visibly, not raise {type(exc).__name__}: {exc}")
        self.assertIn("CONTEXT_UNAVAILABLE", result)

    def index(self):
        return json.loads((self.home / "goals/INDEX.json").read_text())

    def put_index(self, value):
        (self.home / "goals/INDEX.json").write_text(json.dumps(value))

    def test_default_refuses_raw_hash_drift_outside_the_brief(self):
        for number, (_, renderer, _) in enumerate(self.callbacks(), 1):
            path = self.home / CANONICAL[number]
            path.write_bytes(path.read_bytes() + b"\nchanged provenance\n")
            self.assert_unavailable(renderer)

    def test_default_refuses_revision_different_from_index_pin(self):
        for number, (_, renderer, _) in enumerate(self.callbacks(), 1):
            path = self.home / CANONICAL[number]
            path.write_bytes(goal_bytes(number, revision=2))
            index = self.index()
            index["goals"][number - 1]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            self.put_index(index)
            self.assert_unavailable(renderer)

    def test_malformed_missing_or_duplicate_index_never_falls_back(self):
        old = self.home / "goals/GOAL_1_MAKE_MONEY.md"
        old.write_bytes(goal_bytes(1))
        good = self.index()
        invalid = [[], {}, {**good, "schema_version": True}, {**good, "schema_version": 2},
                   {**good, "goals": good["goals"][:2]},
                   {**good, "goals": [good["goals"][0]] * 3}]
        for value in invalid:
            with self.subTest(index=value):
                self.put_index(value)
                self.assert_unavailable(self.callbacks()[0][1])
        index_path = self.home / "goals/INDEX.json"
        for raw in (b"invalid json", b"\xff", b'{"schema_version":1,"schema_version":1,"goals":[]}'):
            index_path.write_bytes(raw)
            self.assert_unavailable(self.callbacks()[0][1])
        index_path.unlink()
        self.assert_unavailable(self.callbacks()[0][1])

    def test_index_entry_pins_are_typed_and_bound_to_goal_and_section(self):
        good = self.index()
        for key, invalid in [("goal_id", True), ("record_id", "ARCHIMEDES-GOAL-2"),
                             ("section", "archimedes.goal2"), ("revision", True), ("revision", 0),
                             ("sha256", "a" * 48), ("sha256", 9), ("canonical", 9)]:
            with self.subTest(key=key, value=invalid):
                index = json.loads(json.dumps(good))
                index["goals"][0][key] = invalid
                self.put_index(index)
                self.assert_unavailable(self.callbacks()[0][1])

    def test_index_paths_cannot_escape_or_be_silently_normalized(self):
        good = self.index()
        outside = Path(self.temp.name) / "outside.md"
        outside.write_bytes(goal_bytes(1))
        for relative in (str(outside), "../outside.md", "goals/../goals/GOAL_1/GOAL_1_MAKE_MONEY.md",
                         "goals//GOAL_1/GOAL_1_MAKE_MONEY.md", "C:\\outside.md"):
            with self.subTest(path=relative):
                index = json.loads(json.dumps(good))
                index["goals"][0]["canonical"] = relative
                self.put_index(index)
                self.assert_unavailable(self.callbacks()[0][1])
        self.put_index(good)
        path = self.home / CANONICAL[1]
        path.unlink()
        path.symlink_to(outside)
        self.assert_unavailable(self.callbacks()[0][1])

    def test_symlinked_index_cannot_escape_profile(self):
        path = self.home / "goals/INDEX.json"
        outside = Path(self.temp.name) / "outside-index.json"
        outside.write_bytes(path.read_bytes())
        path.unlink()
        path.symlink_to(outside)
        self.assert_unavailable(self.callbacks()[0][1])

    def test_source_and_index_reads_are_bounded_before_decode(self):
        path = self.home / CANONICAL[1]
        path.write_bytes(goal_bytes(1) + b" " * 70000)
        index = self.index()
        index["goals"][0]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.put_index(index)
        self.assert_unavailable(self.callbacks()[0][1])
        make_profile(self.home)
        index_path = self.home / "goals/INDEX.json"
        index_path.write_bytes(index_path.read_bytes() + b" " * 20000)
        self.assert_unavailable(self.callbacks()[0][1])

    def test_invalid_sources_fail_without_truncation_even_when_hash_is_re_pinned(self):
        for number, (_, renderer, _) in enumerate(self.callbacks(), 1):
            base = goal_bytes(number)
            fixtures = [b"\xff", base.replace(b"<!-- END GOAL BRIEF -->", b""),
                        base + b"<!-- BEGIN GOAL BRIEF -->", base.replace(b"<!-- BEGIN GOAL BRIEF -->", b"<!-- END GOAL BRIEF -->", 1),
                        base.replace(b"Orientation,", b"x" * 5000 + b"Orientation,")]
            for raw in fixtures:
                path = self.home / CANONICAL[number]
                path.write_bytes(raw)
                index = self.index()
                index["goals"][number - 1]["sha256"] = hashlib.sha256(raw).hexdigest()
                self.put_index(index)
                with self.subTest(goal=number, bytes=len(raw)):
                    self.assert_unavailable(renderer)

    def test_other_profiles_never_attempt_source_lookup(self):
        (self.home / "goals/INDEX.json").unlink()
        for _, renderer, _ in self.callbacks():
            for profile in ("default", "other", ""):
                self.assertEqual(renderer({"profile_name": profile}), "")

    def export(self, *args):
        helpers = Path(self.temp.name) / "host-helper"
        helpers.mkdir(exist_ok=True)
        (helpers / "hermes_constants.py").write_text("import os\nfrom pathlib import Path\ndef get_hermes_home(): return Path(os.environ['HERMES_HOME'])\n")
        env = {"PATH": os.defpath, "HOME": self.temp.name, "HERMES_HOME": str(self.home),
               "PYTHONPATH": str(helpers), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1"}
        return subprocess.run([sys.executable, "-B", str(PLUGIN), "--export", *args],
                              env=env, cwd=self.temp.name, capture_output=True, text=True, timeout=10)

    def test_default_export_and_registered_callbacks_have_exact_parity(self):
        expected = [renderer({"profile_name": "archimedes"}) for _, renderer, _ in self.callbacks()]
        for selection, text in [("1", expected[0]), ("2", expected[1]), ("3", expected[2]), ("all", "\n\n".join(expected))]:
            result = self.export("--goal", selection)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.rstrip("\n"), text)

    def test_all_export_has_no_partial_stdout_when_a_later_source_fails(self):
        (self.home / CANONICAL[3]).unlink()
        result = self.export("--goal", "all")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_single_file_override_checks_selected_goal_and_all_rejects_override(self):
        result = self.export("--goal", "1", "--goal-file", str(self.home / CANONICAL[2]))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        result = self.export("--goal", "all", "--goal-file", str(self.home / CANONICAL[1]))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_each_selected_goal_rejects_another_readable_goal(self):
        for number, (_, renderer, _) in enumerate(self.callbacks(), 1):
            other = 2 if number == 1 else 1
            with self.subTest(goal=number):
                text = renderer({"profile_name": "archimedes"}, goal_path=self.home / CANONICAL[other])
                self.assertIn("CONTEXT_UNAVAILABLE", text)

    def test_source_header_and_brief_identity_revision_must_agree(self):
        for number, (_, renderer, _) in enumerate(self.callbacks(), 1):
            path = self.home / CANONICAL[number]
            for changed in (goal_bytes(number).replace(b"Revision: 1", b"Revision: 2"),
                            goal_bytes(number).replace(f"Record: ARCHIMEDES-GOAL-{number}".encode(), b"Record: ARCHIMEDES-GOAL-9")):
                with self.subTest(goal=number, source=changed[:65]):
                    path.write_bytes(changed)
                    self.assertIn("CONTEXT_UNAVAILABLE", renderer({"profile_name": "archimedes"}, goal_path=path))

    def test_registered_default_lookup_reads_index_mapped_sources(self):
        callbacks = self.callbacks()
        self.assertEqual(len(callbacks), 3)
        for number, (section, renderer, metadata) in enumerate(callbacks, 1):
            with self.subTest(goal=number):
                text = renderer({"profile_name": "archimedes"})
                self.assertNotIn("CONTEXT_UNAVAILABLE", text)
                self.assertIn(f"ARCHIMEDES-GOAL-{number}", text)
                self.assertIn(hashlib.sha256((self.home / CANONICAL[number]).read_bytes()).hexdigest(), text)
                self.assertEqual(section, f"archimedes.goal{number}")
                self.assertEqual(metadata["max_chars"], 4000 if number == 1 else 2600)


if __name__ == "__main__":
    unittest.main()
