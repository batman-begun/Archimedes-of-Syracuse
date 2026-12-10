"""Rebuild the explicit profile payload from repository files only."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build():
    files = []
    def add(source, destination, ownership="package"):
        if source.is_symlink() or not source.is_file():
            raise ValueError("Only regular files are allowed")
        files.append({"source": source.relative_to(ROOT).as_posix(), "destination": destination,
                      "sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "ownership": ownership,
                      "executable": bool(source.stat().st_mode & 0o111)})
    for source in sorted((ROOT / "profiles/archimedes").rglob("*")):
        if source.is_file() and source.name != ".DS_Store" and "__pycache__" not in source.parts:
            relative = source.relative_to(ROOT / "profiles/archimedes").as_posix()
            add(source, relative, "user-template" if relative in ("config.yaml", ".env.example") else "package")
    for folder, destination in (("archimedes", "lib/archimedes"), ("tools", "lib/tools"),
                                ("integrations", "plugins"), ("mechanisms", "mechanisms")):
        for source in sorted((ROOT / folder).rglob("*")):
            if (source.is_file() and "__pycache__" not in source.parts and "tests" not in source.parts
                    and source.suffix in (".py", ".md", ".yaml")):
                relative = source.relative_to(ROOT / folder).as_posix()
                if folder == "integrations" and relative.startswith("hermes-goal-context/"):
                    relative = "archimedes-goal-context/" + relative.split("/", 1)[1]
                add(source, destination + "/" + relative)
    for name in ("LICENSE", "NOTICE", "dependencies.lock.json", "packaging/SKILLS.json"):
        add(ROOT / name, "distribution/" + Path(name).name)
    for source in (ROOT / "licenses").glob("*"):
        add(source, "distribution/licenses/" + source.name)
    files.sort(key=lambda item: item["destination"])
    data = {"schema_version": 1, "version": "0.1.0", "license": "Apache-2.0",
            "lifecycle": "INERT", "files": files}
    (ROOT / "packaging/MANIFEST.json").write_text(json.dumps(data, indent=2) + "\n")
    return data


if __name__ == "__main__":
    print(json.dumps({"files": len(build()["files"])}))
