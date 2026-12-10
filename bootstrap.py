#!/usr/bin/env python3
"""Build, install and inspect an inert Archimedes profile. Python standard library only."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tempfile
import types
import uuid

ROOT = Path(__file__).resolve().parent
RECEIPT = ".archimedes-install.json"
BACKUPS = ".archimedes-backups"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def relative(value):
    if not isinstance(value, str) or not value or "\\" in value or ":" in value:
        raise ValueError("Expected a normalized relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or str(path) != value or value == ".":
        raise ValueError("Path escapes the package")
    return path


def safe_path(root, name):
    path = root
    for part in relative(name).parts:
        path = path / part
        if path.is_symlink():
            raise ValueError("Symlinks are not package targets: " + name)
    return path


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON field")
            result[key] = value
        return result
    return json.loads(path.read_text(), object_pairs_hook=unique)


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with tmp.open("x") as out:
            json.dump(value, out, indent=2, sort_keys=True)
            out.write("\n")
        tmp.chmod(0o600)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def manifest():
    data = read_json(ROOT / "packaging/MANIFEST.json")
    if data.get("schema_version") != 1 or not data.get("files"):
        raise ValueError("Unsupported or empty package manifest")
    seen = set()
    blocked_roots = {"auth.json", ".env", "state.db", "cron", "sessions", "memories", "logs", "backups", "plugin-data"}
    for item in data["files"]:
        dest = str(relative(item["destination"]))
        if dest in seen or dest.startswith(".archimedes"):
            raise ValueError("Duplicate or reserved target")
        seen.add(dest)
        if PurePosixPath(dest).parts[0] in blocked_roots or dest.startswith("goals/work/"):
            raise ValueError("Instance state is not a distribution payload: " + dest)
        src = safe_path(ROOT, item["source"])
        if not src.is_file() or digest(src.read_bytes()) != item["sha256"]:
            raise ValueError("Payload hash mismatch: " + item["source"])
        if item.get("ownership") not in ("package", "user-template"):
            raise ValueError("Unknown ownership")
    for dest in seen:
        if any(str(parent) in seen for parent in PurePosixPath(dest).parents):
            raise ValueError("Overlapping destination paths")
    return data


def destination(value):
    raw = Path(value).expanduser().absolute()
    # Refuse an alias to a live profile even when the leaf does not exist yet.
    for path in (raw, *raw.parents):
        if path.is_symlink():
            raise ValueError("Destination ancestors must not be symlinks")
    home = raw.resolve()
    if home == ROOT or home in ROOT.parents or ROOT in home.parents:
        raise ValueError("Install outside the source repository")
    return home


@contextmanager
def exclusive(home):
    import fcntl
    # A stable inode outside the installation survives staging swaps.
    lock = home.parent / ("." + home.name + ".archimedes.lock")
    if lock.is_symlink():
        raise ValueError("Symlinked install lock")
    with lock.open("a") as fd:
        os.chmod(lock, 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def receipt(home):
    value = read_json(safe_path(home, RECEIPT))
    if value.get("schema_version") != 1 or not isinstance(value.get("owned"), dict):
        raise ValueError("Invalid installation receipt")
    for name, info in value["owned"].items():
        relative(name)
        if name.startswith(".archimedes") or info.get("ownership") not in ("package", "user-template"):
            raise ValueError("Invalid owned path")
    return value


def checked_owned(home, old):
    for name, info in old["owned"].items():
        target = safe_path(home, name)
        if info["ownership"] == "package":
            if not target.is_file() or digest(target.read_bytes()) != info["sha256"]:
                raise ValueError("Package file changed; reconcile before update: " + name)
            if "mode" in info and target.stat().st_mode & 0o777 != info["mode"]:
                raise ValueError("Package file mode changed: " + name)


def dependency_payload(sources):
    """Read selected dependency files from exact Git objects, never local working bytes."""
    lock = read_json(ROOT / "dependencies.lock.json")
    skills = read_json(ROOT / "packaging/SKILLS.json")["skills"]
    payload = {}
    for name, dep in lock["dependencies"].items():
        checkout = safe_path(sources, name)
        head = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip()
        if head != dep["commit"]:
            raise ValueError("Dependency checkout revision mismatch: " + name)
        def content(path):
            relative(path)
            return subprocess.check_output(["git", "-C", str(checkout), "show", head + ":" + path])
        for path, pin in dep.get("files", {}).items():
            if digest(content(path)) != pin:
                raise ValueError("Dependency source pin mismatch: " + name)
        entries = subprocess.check_output(["git", "-C", str(checkout), "ls-tree", "-rz", "HEAD"], text=True)
        inherited = {"skills/" + s["path"] + "/" for s in skills if s["delivery"] == "hermes-pinned"}
        for entry in entries.split("\0"):
            if not entry:
                continue
            metadata, path = entry.split("\t", 1)
            selected = (any(path.startswith(prefix) for prefix in inherited) if name == "hermes-agent" else
                        path.startswith(("heartbeat2/", "skills/", "assets/")) or
                        path in ("__init__.py", "plugin.yaml", "LICENSE", "README.md", "SECURITY.md"))
            if not selected:
                continue
            if metadata.split()[0] not in ("100644", "100755"):
                raise ValueError("Dependency payload must be regular files")
            target = path if name == "hermes-agent" else "plugins/heartbeat2/" + path
            relative(target)
            payload[target] = {"bytes": content(path), "executable": metadata.split()[0] == "100755"}
        if name == "hermes-agent":
            for skill in skills:
                if skill["delivery"] == "hermes-pinned":
                    path = "skills/" + skill["path"] + "/SKILL.md"
                    if path not in payload or digest(payload[path]["bytes"]) != skill["source_sha256"]:
                        raise ValueError("Inherited skill snapshot mismatch: " + path)
    return payload


def materialize(stage, data, previous=None, dependencies=None):
    owned = {}
    for item in data["files"]:
        name = item["destination"]
        target = safe_path(stage, name)
        old = previous and previous["owned"].get(name)
        if item["ownership"] == "user-template" and target.exists() and old:
            owned[name] = dict(old)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(safe_path(ROOT, item["source"]).read_bytes())
        mode = 0o700 if item.get("executable") else 0o600
        target.chmod(mode)
        owned[name] = {"sha256": item["sha256"], "ownership": item["ownership"], "mode": mode}
    for name, entry in (dependencies or {}).items():
        raw = entry["bytes"]
        if name in owned:
            raise ValueError("Dependency overlaps Archimedes-owned payload")
        target = safe_path(stage, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        mode = 0o700 if entry["executable"] else 0o600
        target.chmod(mode)
        owned[name] = {"sha256": digest(raw), "ownership": "package", "mode": mode}
    result = {"schema_version": 1, "version": data["version"],
              "manifest_sha256": digest((ROOT / "packaging/MANIFEST.json").read_bytes()),
              "lifecycle": "INERT", "dependencies_provisioned": dependencies is not None, "owned": owned}
    atomic_json(stage / RECEIPT, result)


def install(home, *, update=False, sources=None):
    data = manifest()
    dependencies = dependency_payload(sources) if sources is not None else None
    home.parent.mkdir(parents=True, exist_ok=True)
    with exclusive(home):
        if update:
            old = receipt(home)
            if old.get("dependencies_provisioned") and dependencies is None:
                raise ValueError("Update requires the pinned dependency sources used by this installation")
            checked_owned(home, old)
            for name in [x["destination"] for x in data["files"]] + list(dependencies or {}):
                target = safe_path(home, name)
                if target.exists() and name not in old["owned"]:
                    raise ValueError("New payload would overwrite user data: " + name)
        elif home.exists():
            raise ValueError("Install requires a new directory; use update for a managed profile")
        stage = Path(tempfile.mkdtemp(prefix=".archimedes-stage-", dir=home.parent))
        try:
            if update:
                # Copy only ordinary files; refuse links instead of traversing them.
                for path in home.rglob("*"):
                    if path.is_symlink():
                        raise ValueError("Update refuses a symlinked profile; use a scoped manual plan")
                shutil.copytree(home, stage, dirs_exist_ok=True)
                new_names = {item["destination"] for item in data["files"]} | set(dependencies or {})
                for name, info in old["owned"].items():
                    if name not in new_names and info["ownership"] == "package":
                        safe_path(stage, name).unlink()
            materialize(stage, data, old if update else None, dependencies)
            inspect_profile(stage)
            backup_id = None
            if update:
                backup_id = uuid.uuid4().hex
                backup = safe_path(home, BACKUPS) / backup_id
                backup.mkdir(parents=True, mode=0o700)
                # Backup package-owned bytes and receipt only; never copy user stores.
                for name, info in old["owned"].items():
                    if info["ownership"] == "package":
                        dst = safe_path(backup, name)
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(safe_path(home, name), dst)
                atomic_json(backup / RECEIPT, old)
                atomic_json(backup / "restore.json", {"after_receipt_sha256": digest((stage / RECEIPT).read_bytes())})
                # Include this new backup in the staged profile before swapping.
                shutil.copytree(backup, stage / BACKUPS / backup_id)
                displaced = home.with_name(".archimedes-old-" + uuid.uuid4().hex)
                home.rename(displaced)
                try:
                    stage.rename(home)
                except BaseException:
                    displaced.rename(home)
                    raise
                shutil.rmtree(displaced)
            else:
                stage.rename(home)
            return {"ok": True, "version": data["version"], "lifecycle": "INERT",
                    "home": str(home), "files": len(data["files"]) + len(dependencies or {}),
                    "dependencies_provisioned": dependencies is not None, "rollback_id": backup_id}
        finally:
            if stage.exists():
                shutil.rmtree(stage)


def rollback(home, ident):
    if len(ident) != 32 or any(c not in "0123456789abcdef" for c in ident):
        raise ValueError("Invalid rollback ID")
    with exclusive(home):
        current = receipt(home)
        checked_owned(home, current)
        backup = safe_path(home, BACKUPS + "/" + ident)
        expected = read_json(backup / "restore.json")
        if digest((home / RECEIPT).read_bytes()) != expected["after_receipt_sha256"]:
            raise ValueError("Rollback is not the immediate predecessor")
        old = receipt(backup)
        # Verify every before-image before touching any installed file.
        checked_owned(backup, old)
        stage = Path(tempfile.mkdtemp(prefix=".archimedes-rollback-", dir=home.parent))
        try:
            if any(path.is_symlink() for path in home.rglob("*")):
                raise ValueError("Rollback refuses a symlinked profile")
            shutil.copytree(home, stage, dirs_exist_ok=True)
            for name, info in current["owned"].items():
                if info["ownership"] == "package" and name not in old["owned"]:
                    safe_path(stage, name).unlink()
            for name, info in old["owned"].items():
                if info["ownership"] == "package":
                    target = safe_path(stage, name)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(safe_path(backup, name), target)
            atomic_json(stage / RECEIPT, old)
            inspect_profile(stage)
            displaced = home.with_name(".archimedes-old-" + uuid.uuid4().hex)
            home.rename(displaced)
            try:
                stage.rename(home)
            except BaseException:
                displaced.rename(home)
                raise
            shutil.rmtree(displaced)
        finally:
            if stage.exists():
                shutil.rmtree(stage)
    return {"ok": True, "restored_version": old["version"], "user_data": "preserved"}


def inspect_profile(home):
    saved = receipt(home)
    checked_owned(home, saved)
    source = safe_path(home, "plugins/archimedes-goal-context/__init__.py")
    spec = importlib.util.spec_from_file_location("archimedes_distribution_goal_check", source)
    plugin = importlib.util.module_from_spec(spec)
    previous_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(plugin)
    finally:
        sys.dont_write_bytecode = previous_bytecode
    callbacks = []
    context = types.SimpleNamespace(register_system_prompt_section=lambda *a, **kw: callbacks.append((a, kw)))
    plugin.register(context)
    helper = types.ModuleType("hermes_constants")
    helper.get_hermes_home = lambda: home
    sentinel = object()
    prior = sys.modules.get("hermes_constants", sentinel)
    try:
        # Offline interface fixture only; no host manager or session/model is started.
        sys.modules["hermes_constants"] = helper
        for args, _ in callbacks:
            rendered = args[1]({"profile_name": "archimedes"})
            if "CONTEXT_UNAVAILABLE" in rendered or "SHA-256:" not in rendered:
                raise ValueError("Goal context unavailable")
    finally:
        if prior is sentinel:
            sys.modules.pop("hermes_constants", None)
        else:
            sys.modules["hermes_constants"] = prior
    return {"ok": True, "version": saved["version"], "owned_hashes": "PASS",
            "dependencies_provisioned": saved.get("dependencies_provisioned", False),
            "goal_callbacks": len(callbacks), "callback_host": "offline fixture",
            "runtime_delivery": "NOT_RUN", "clean_device_viability": "NOT_RUN"}


def fetch_dependencies(dest):
    lock = read_json(ROOT / "dependencies.lock.json")
    dest.mkdir(parents=True, exist_ok=True)
    results = []
    for name, dep in lock["dependencies"].items():
        target = dest / name
        if target.exists():
            raise ValueError("Dependency destination already exists: " + name)
        try:
            subprocess.run(["git", "init", "--quiet", str(target)], check=True)
            subprocess.run(["git", "-C", str(target), "fetch", "--quiet", "--depth", "1", dep["repository"], dep["commit"]], check=True)
            subprocess.run(["git", "-C", str(target), "checkout", "--quiet", "--detach", "FETCH_HEAD"], check=True)
            head = subprocess.check_output(["git", "-C", str(target), "rev-parse", "HEAD"], text=True).strip()
            if head != dep["commit"]:
                raise ValueError("Dependency revision mismatch")
            for path, pin in dep.get("files", {}).items():
                if digest(safe_path(target, path).read_bytes()) != pin:
                    raise ValueError("Dependency file mismatch")
        except BaseException:
            shutil.rmtree(target, ignore_errors=True)
            raise
        results.append({"dependency": name, "commit": head, "path": str(target)})
    return {"ok": True, "sources_only": True, "dependencies": results}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("verify")
    for name in ("plan", "install", "update", "doctor", "rollback"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--home", required=True)
        if name in ("plan", "install", "update"):
            cmd.add_argument("--dependencies", type=Path, help="Exact source checkouts created by fetch-dependencies")
        if name == "rollback":
            cmd.add_argument("--id", required=True)
    fetch = commands.add_parser("fetch-dependencies")
    fetch.add_argument("--destination", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "verify":
            data = manifest()
            result = {"ok": True, "version": data["version"], "files": len(data["files"])}
        elif args.command == "fetch-dependencies":
            result = fetch_dependencies(destination(args.destination))
        else:
            home = destination(args.home)
            if args.command == "plan":
                data = manifest()
                dependencies = dependency_payload(args.dependencies) if args.dependencies is not None else {}
                result = {"home": str(home), "exists": home.exists(),
                          "writes": sorted([x["destination"] for x in data["files"]] + list(dependencies)),
                          "dependency_files": len(dependencies),
                          "model_calls": 0, "services_started": 0, "jobs_created": 0}
            elif args.command == "doctor":
                result = inspect_profile(home)
            elif args.command == "rollback":
                result = rollback(home, args.id)
            else:
                result = install(home, update=args.command == "update", sources=args.dependencies)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
