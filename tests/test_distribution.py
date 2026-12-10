"""Adversarial package boundaries and user-data preservation in disposable roots."""
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import bootstrap as b


class DistributionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / "profile"

    def test_complete_inert_install_and_callbacks_without_original_profile(self):
        result = b.install(self.home)
        self.assertEqual("INERT", result["lifecycle"])
        report = b.inspect_profile(self.home)
        self.assertEqual(3, report["goal_callbacks"])
        self.assertEqual("NOT_RUN", report["runtime_delivery"])
        self.assertFalse((self.home / "goals/work").exists())
        self.assertFalse((self.home / "cron").exists())
        self.assertFalse((self.home / "auth.json").exists())
        config = json.loads((self.home / "config.yaml").read_text())
        self.assertFalse(config["plugins"]["entries"]["heartbeat2"]["enabled"])
        self.assertFalse(config["auth"]["adopt_external_logins"])
        script = self.home / "skills/creative/hallmark-web-design/scripts/install-upstream.sh"
        self.assertEqual(0o700, script.stat().st_mode & 0o777)

    def test_update_and_rollback_preserve_user_config_and_state(self):
        b.install(self.home)
        state = self.home / "goals/work/records/user.json"
        state.parent.mkdir(parents=True)
        state.write_text("private user record")
        config = self.home / "config.yaml"
        config.write_text('{"local": true}\n')
        result = b.install(self.home, update=True)
        b.rollback(self.home, result["rollback_id"])
        self.assertEqual("private user record", state.read_text())
        self.assertEqual('{"local": true}\n', config.read_text())
        self.assertTrue(b.inspect_profile(self.home)["ok"])

    def test_update_refuses_authored_drift_and_symlinked_user_directory(self):
        b.install(self.home)
        soul = self.home / "SOUL.md"
        soul.write_text("local edit")
        with self.assertRaisesRegex(ValueError, "changed"):
            b.install(self.home, update=True)
        self.assertEqual("local edit", soul.read_text())
        # Reset only the synthetic fixture to exercise an independent link case.
        soul.write_bytes((b.ROOT / "profiles/archimedes/SOUL.md").read_bytes())
        (self.home / "outside").symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symlink"):
            b.install(self.home, update=True)

    def test_rollback_verifies_all_before_images_before_writing(self):
        b.install(self.home)
        result = b.install(self.home, update=True)
        before = (self.home / "SOUL.md").read_bytes()
        backup = self.home / b.BACKUPS / result["rollback_id"]
        (backup / "SOUL.md").write_text("corrupt backup")
        with self.assertRaisesRegex(ValueError, "changed"):
            b.rollback(self.home, result["rollback_id"])
        self.assertEqual(before, (self.home / "SOUL.md").read_bytes())

    def test_install_refuses_existing_profile_and_alias(self):
        self.home.mkdir()
        (self.home / "user.txt").write_text("preserve")
        with self.assertRaisesRegex(ValueError, "new directory"):
            b.install(self.home)
        alias = self.root / "alias"
        alias.symlink_to(self.home, target_is_directory=True)
        with self.assertRaises(ValueError):
            b.destination(alias)
        self.assertEqual("preserve", (self.home / "user.txt").read_text())

    def test_payload_corruption_and_path_traversal_are_rejected(self):
        original = b.read_json
        for mutation in ("hash", "traversal", "duplicate", "instance_state"):
            data = original(b.ROOT / "packaging/MANIFEST.json")
            if mutation == "hash":
                data["files"][0]["sha256"] = "0" * 64
            elif mutation == "traversal":
                data["files"][0]["destination"] = "../outside"
            elif mutation == "duplicate":
                data["files"].append(data["files"][0])
            else:
                data["files"][0]["destination"] = "goals/work/private-task.json"
            with patch.object(b, "read_json", return_value=data):
                with self.assertRaises(ValueError):
                    b.install(self.home)
            self.assertFalse(self.home.exists())

    def test_new_package_cannot_overwrite_unowned_user_file(self):
        b.install(self.home)
        (self.home / "reserved.txt").write_text("user")
        read = b.read_json
        def changed(path):
            value = read(path)
            if path.name == "MANIFEST.json":
                extra = dict(value["files"][0], destination="reserved.txt")
                value["files"].append(extra)
            return value
        with patch.object(b, "read_json", side_effect=changed):
            with self.assertRaisesRegex(ValueError, "user data"):
                b.install(self.home, update=True)
        self.assertEqual("user", (self.home / "reserved.txt").read_text())

    def test_update_replaces_owned_files_and_rollback_restores_previous_version(self):
        b.install(self.home)
        read = b.read_json
        original_bytes = (self.home / "SOUL.md").read_bytes()
        replacement = self.root / "replacement.md"
        replacement.write_bytes(original_bytes + b"\nNew template version.\n")
        def changed(path):
            value = read(path)
            if path.name == "MANIFEST.json":
                value["version"] = "0.2.0-test"
                for item in value["files"]:
                    if item["destination"] == "SOUL.md":
                        item["source"] = "replacement.md"
                        item["sha256"] = b.digest(replacement.read_bytes())
            return value
        safe = b.safe_path
        def source(root, name):
            return replacement if root == b.ROOT and name == "replacement.md" else safe(root, name)
        with patch.object(b, "read_json", side_effect=changed), patch.object(b, "safe_path", side_effect=source):
            result = b.install(self.home, update=True)
        self.assertEqual(replacement.read_bytes(), (self.home / "SOUL.md").read_bytes())
        b.rollback(self.home, result["rollback_id"])
        self.assertEqual(original_bytes, (self.home / "SOUL.md").read_bytes())

    def test_relocated_repository_is_the_only_install_input(self):
        copy = self.root / "download"
        copy.mkdir()
        data = b.manifest()
        for name in {"bootstrap.py", "packaging/MANIFEST.json"} | {f["source"] for f in data["files"]}:
            target = copy / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(b.ROOT / name, target)
        spec = importlib.util.spec_from_file_location("relocated_bootstrap", copy / "bootstrap.py")
        relocated = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(relocated)
        relocated.install(self.home)
        shutil.rmtree(copy)
        self.assertTrue(b.inspect_profile(self.home)["ok"])


if __name__ == "__main__":
    unittest.main()
