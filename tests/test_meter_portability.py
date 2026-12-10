"""The meter binds to its installed root and records only selected metadata."""
import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile
import types
import unittest
from unittest.mock import patch


class MeterPortabilityTests(unittest.TestCase):
    def test_relocated_meter_scopes_hooks_and_excludes_request_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "new-profile"
            plugin = home / "plugins/archimedes-resource-meter"
            source = Path(__file__).resolve().parents[1] / "integrations/archimedes-resource-meter"
            shutil.copytree(source, plugin, ignore=shutil.ignore_patterns("__pycache__"))
            spec = importlib.util.spec_from_file_location("portable_test_meter", plugin / "__init__.py",
                                                         submodule_search_locations=[str(plugin)])
            module = importlib.util.module_from_spec(spec)
            hooks = {}
            commands = {}
            context = types.SimpleNamespace(register_hook=lambda key, callback: hooks.update({key: callback}),
                                            register_command=lambda key, **kw: commands.update({key: kw}))
            helper = types.ModuleType("hermes_constants")
            helper.get_hermes_home = lambda: home
            with patch.dict(sys.modules, {"portable_test_meter": module, "hermes_constants": helper}):
                spec.loader.exec_module(module)
                module.register(context)
                self.assertEqual(5, len(hooks))
                hooks["pre_api_request"](api_request_id="private-id", retry_count=0, session_id="private-session",
                                         messages="DO_NOT_STORE_BODY", authorization="DO_NOT_STORE_AUTH")
                report = commands["resources"]["handler"]()
                self.assertIn('"cost_status": "UNKNOWN"', report)
                db = (home / "plugin-data/resource-meter/usage.sqlite3").read_bytes()
                for value in (b"DO_NOT_STORE", b"private-id", b"private-session"):
                    self.assertNotIn(value, db)
                hooks.clear()
                helper.get_hermes_home = lambda: Path(tmp) / "other/new-profile"
                module.register(context)
                self.assertEqual({}, hooks)


if __name__ == "__main__":
    unittest.main()
