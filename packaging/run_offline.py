"""Run inspected fixture suites with isolated homes and denied network/native execution."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def main():
    if os.environ.get("ARCHIMEDES_OFFLINE_CHILD") != "1":
        with tempfile.TemporaryDirectory(prefix="archimedes-checks-") as tmp:
            home = Path(tmp)
            profile = home / ".hermes/profiles/archimedes"
            (profile / "cache/scratch").mkdir(parents=True)
            (profile / "scripts").mkdir()
            shutil.copy2(ROOT / "tools/deal_desk/production_wrapper.py", profile / "scripts/deal_desk_production_v4.py")
            env = dict(os.environ, HOME=str(home), HERMES_HOME=str(profile), TMPDIR=str(home),
                       ARCHIMEDES_OFFLINE_CHILD="1", ARCHIMEDES_EMAIL_ACCOUNT="sender@example.test",
                       ARCHIMEDES_COLONY_ACCOUNT="example-agent", ARCHIMEDES_PROFILE_HOME=str(profile), PYTHONDONTWRITEBYTECODE="1")
            guard = home / "guard"
            guard.mkdir()
            (guard / "sitecustomize.py").write_text('''import sys
def guard(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.bind", "os.system", "os.posix_spawn"}:
        raise RuntimeError("Offline verification forbids network and shell effects")
    if event == "subprocess.Popen":
        from pathlib import Path
        if not Path(args[0]).name.startswith("python"):
            raise RuntimeError("Offline verification permits only Python fixture subprocesses")
sys.addaudithook(guard)
''')
            env["PYTHONPATH"] = os.pathsep.join([str(guard), str(ROOT), str(ROOT / "tests")])
            return subprocess.call([sys.executable, "-B", str(Path(__file__).resolve()), *sys.argv[1:]], cwd=ROOT, env=env)
    group = sys.argv[1] if len(sys.argv) > 1 else "core"
    folders = {"core": ROOT / "tests", "work": ROOT / "profiles/archimedes/goals/tests",
               "memory": ROOT / "mechanisms/behavioral-memory/tests", "awareness": ROOT / "mechanisms/awareness/tests"}
    folder = folders[group]
    if group == "memory":
        sys.path.insert(0, str(folder.parent))
    sys.path.insert(0, str(ROOT))
    suite = unittest.defaultTestLoader.discover(str(folder))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
