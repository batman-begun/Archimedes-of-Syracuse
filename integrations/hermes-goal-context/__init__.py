"""Profile-scoped, read-only G1/G2/G3 orientation. No tools or network access."""
import json
import re
from hashlib import sha256
from pathlib import Path, PurePosixPath

__version__ = "0.3.0"
BEGIN = "<!-- BEGIN GOAL BRIEF -->"
END = "<!-- END GOAL BRIEF -->"
SECTION_ID = "archimedes.goal1"
MAX_RENDERED_CHARS = 3900
MAX_SOURCE_BYTES = 65536
MAX_INDEX_BYTES = 16384


def _read_limited(path, limit):
    if not path.is_file():
        raise ValueError("Expected a regular source file")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Source exceeds the bounded read limit")
    return raw


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON mapping key")
        result[key] = value
    return result


def _relative_path(value):
    if not isinstance(value, str) or not value or "\\" in value or ":" in value:
        raise ValueError("Source paths must be normalized profile-relative POSIX paths")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or value != path.as_posix() or value == ".":
        raise ValueError("Absolute, parent-traversing or normalized-away paths are forbidden")
    return path


def _inside(home, relative):
    path = (home / _relative_path(relative)).resolve(strict=True)
    if not path.is_relative_to(home):
        raise ValueError("Source path escapes the profile root")
    return path


def _goal_record(number, *, home=None):
    if home is None:
        from hermes_constants import get_hermes_home
        home = get_hermes_home()
    home = Path(home).resolve(strict=True)
    index = json.loads(_read_limited(_inside(home, "goals/INDEX.json"), MAX_INDEX_BYTES).decode("utf-8"),
                       object_pairs_hook=_unique_object)
    if not isinstance(index, dict) or type(index.get("schema_version")) is not int or index["schema_version"] != 1:
        raise ValueError("Unsupported goal INDEX schema")
    entries = index.get("goals")
    if not isinstance(entries, list) or len(entries) != 3:
        raise ValueError("INDEX must declare exactly G1, G2 and G3")
    by_number = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Each goal entry must be a mapping")
        goal = entry.get("goal_id")
        if type(goal) is not int or goal not in (1, 2, 3) or goal in by_number:
            raise ValueError("Invalid or duplicate goal identity")
        if entry.get("record_id") != f"ARCHIMEDES-GOAL-{goal}" or entry.get("section") != f"archimedes.goal{goal}":
            raise ValueError("INDEX goal/record/section identity mismatch")
        if type(entry.get("revision")) is not int or entry["revision"] < 1:
            raise ValueError("A positive integer revision pin is required")
        digest = entry.get("sha256")
        if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
            raise ValueError("An exact lowercase raw SHA-256 pin is required")
        _relative_path(entry.get("canonical"))
        by_number[goal] = entry
    entry = by_number[number]
    return _inside(home, entry["canonical"]), entry


def build_context(goal_path, *, goal_number=None, expected_revision=None, expected_sha256=None):
    """Validate exact raw bytes and full-header/brief parity; never truncate."""
    path = Path(goal_path)
    raw = _read_limited(path, MAX_SOURCE_BYTES)
    digest = sha256(raw).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError("Raw source hash differs from INDEX pin")
    text = raw.decode("utf-8")
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(BEGIN) >= text.index(END):
        raise ValueError("The canonical record needs exactly one ordered brief block")
    brief = text.split(BEGIN, 1)[1].split(END, 1)[0].strip()
    records = re.findall(r"(?m)^Record:[ \t]*(ARCHIMEDES-GOAL-[1-3])[ \t]*\r?$", text)
    revisions = re.findall(r"(?m)^Revision:[ \t]*([1-9][0-9]*)[ \t]*\r?$", text)
    first = re.search(r"\bRecord (ARCHIMEDES-GOAL-[1-3]), revision ([1-9][0-9]*)\.$",
                      brief.splitlines()[0] if brief else "")
    if len(records) != 1 or len(revisions) != 1 or first is None:
        raise ValueError("A unique full header and first-line brief identity/revision are required")
    number = int(records[0].rsplit("-", 1)[1]) if goal_number is None else goal_number
    if type(number) is not int or number not in (1, 2, 3):
        raise ValueError("Unsupported selected goal")
    if records[0] != f"ARCHIMEDES-GOAL-{number}" or first.groups() != (records[0], revisions[0]):
        raise ValueError("Selected goal, header and brief identity/revision must agree")
    if expected_revision is not None and int(revisions[0]) != expected_revision:
        raise ValueError("Source revision differs from INDEX pin")
    rendered = f"Goal source: {path}\nSHA-256: {digest}\n\n{brief}"
    if len(rendered) > (MAX_RENDERED_CHARS if number == 1 else 2500):
        raise ValueError("The complete goal brief must fit without truncation")
    return rendered


def goal_context(number, *, goal_path=None):
    """The shared startup/export boundary; explicit override still validates selected ID."""
    if type(number) is not int or number not in (1, 2, 3):
        raise ValueError("Unsupported selected goal")
    if goal_path is not None:
        return build_context(goal_path, goal_number=number)
    path, entry = _goal_record(number)
    return build_context(path, goal_number=number, expected_revision=entry["revision"], expected_sha256=entry["sha256"])


def _render(session_info, number, goal_path):
    if session_info.get("profile_name") != "archimedes":
        return ""
    try:
        return goal_context(number, goal_path=goal_path)
    except (OSError, ValueError):
        if number == 1:
            return (
                "ARCHIMEDES_GOAL_CONTEXT_UNAVAILABLE: the canonical GOAL #1 source "
                "is missing, invalid, or too long. Report this context failure; do not "
                "invent policy or make money-project Go/No-Go decisions from an incomplete brief."
            )
        return (
            f"ARCHIMEDES_GOAL{number}_CONTEXT_UNAVAILABLE: canonical source missing, "
            "invalid, wrong identity or oversized. Report the failure; do not invent "
            "authority, resume stopped work or assign owned-time content."
        )


def render_goal(session_info, *, goal_path=None):
    return _render(session_info, 1, goal_path)


def render_additional_goal(session_info, *, goal_number, goal_path=None):
    return _render(session_info, goal_number, goal_path)


def register(ctx):
    from functools import partial
    ctx.register_system_prompt_section(SECTION_ID, render_goal, position="after_memory", max_chars=4000)
    for number in (2, 3):
        ctx.register_system_prompt_section(
            f"archimedes.goal{number}", partial(render_additional_goal, goal_number=number),
            position="after_memory", max_chars=2600,
        )


def main():
    """Export all selected sections atomically; never print partial successful output."""
    import argparse
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--export", action="store_true", required=True)
    parser.add_argument("--goal", choices=("1", "2", "3", "all"), default="1")
    parser.add_argument("--goal-file", type=Path)
    args = parser.parse_args()
    if args.goal == "all" and args.goal_file is not None:
        parser.error("--goal-file requires a single selected goal")
    try:
        selected = (1, 2, 3) if args.goal == "all" else (int(args.goal),)
        sections = [goal_context(number, goal_path=args.goal_file) for number in selected]
        print("\n\n".join(sections))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Goal context export failed: {exc}\n")


if __name__ == "__main__":
    main()
