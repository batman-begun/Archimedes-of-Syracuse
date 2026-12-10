#!/usr/bin/env python3
"""Small, file-backed goal/project/task work-record CLI.

This is validation and optimistic-concurrency support. It is not an
authorization engine, scheduler, lease system, or OS sandbox. The optional
package-check command validates the shape of a task contract; it cannot
establish that the scope, authority, acceptance, or evidence is correct.
"""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import sys
import tempfile


SCHEMA_VERSION = 1
KINDS = {"project", "subgoal", "task"}
STATUSES = {
    "proposed", "ready", "active", "waiting", "blocked", "needs_review",
    "completed", "stopped", "revoked", "expired", "unknown",
}
TERMINAL_STATUSES = {"completed", "stopped", "revoked", "expired"}
TASK_TRANSITIONS = {
    "proposed": {"ready", "waiting", "blocked", "stopped", "revoked", "expired", "unknown"},
    "ready": {"active", "waiting", "blocked", "stopped", "revoked", "expired", "unknown"},
    "active": {"needs_review", "waiting", "blocked", "stopped", "revoked", "expired", "unknown"},
    "waiting": {"ready", "stopped", "revoked", "expired", "unknown"},
    "blocked": {"ready", "stopped", "revoked", "expired", "unknown"},
    "needs_review": {"active", "completed", "blocked", "stopped", "revoked", "expired", "unknown"},
    "unknown": {"needs_review", "blocked", "stopped", "revoked", "expired"},
}
SAFE_ID = re.compile(r"^[a-z][a-z0-9-]{0,79}$")
LIST_FIELDS = {"acceptance", "evidence", "artifacts", "uncertainties"}
SCALAR_PROGRESS_FIELDS = {"checkpoint", "next_action"}
CREATE_FIELDS = {
    "id", "goal_id", "kind", "parent_id", "title", "owner", "authority",
    "budget", "checkpoint", "next_action", "acceptance", "evidence",
    "artifacts", "uncertainties", "status", "scope",
}
PATCH_FIELDS = {
    "title", "owner", "authority", "budget", "checkpoint", "next_action",
    "acceptance", "evidence", "artifacts", "uncertainties", "status", "reason",
}
RECORD_FIELDS = {
    "schema_version", "id", "goal_id", "kind", "parent_id", "title", "scope",
    "status", "owner", "authority", "budget", "checkpoint", "next_action",
    "acceptance", "evidence", "artifacts", "uncertainties", "version",
    "updated_at", "audit",
}


class CLIError(Exception):
    """A user-facing validation, storage, or concurrency error."""


def now_utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def is_safe_id(value):
    return isinstance(value, str) and SAFE_ID.fullmatch(value) is not None


def expected_scope(goal_id):
    return "infrastructure" if goal_id == 3 else "work"


def require_string(value, field, nonempty=True):
    if not isinstance(value, str) or (nonempty and not value.strip()):
        raise CLIError(f"{field} must be a non-empty string")


def require_list_of_strings(value, field):
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise CLIError(f"{field} must be a list of strings")


def is_placeholder_text(value):
    normalized = " ".join(value.strip().lower().split())
    return normalized == "unspecified" or normalized.startswith((
        "replace with", "tbd", "todo", "template only", "example:"
    ))


def require_choice(value, field, choices):
    if not isinstance(value, str) or value not in choices:
        raise CLIError(f"{field} is invalid")


def require_goal_id(value):
    if type(value) is not int or value not in (1, 2, 3):
        raise CLIError("goal_id must be integer 1, 2, or 3")


def require_version(value, field="version"):
    if type(value) is not int or value < 1:
        raise CLIError(f"{field} must be a positive integer")


def require_safe_id(value, field="id"):
    if not is_safe_id(value):
        raise CLIError(f"{field} must match lowercase safe id syntax (1-80 chars, starting with a letter)")


def validate_audit(audit):
    if not isinstance(audit, list):
        raise CLIError("audit must be a list")
    required = {"previous_status", "new_status", "version", "timestamp", "reason"}
    for event in audit:
        if not isinstance(event, dict) or set(event) != required:
            raise CLIError("audit events have an invalid schema")
        require_choice(event["previous_status"], "audit previous_status", STATUSES)
        require_choice(event["new_status"], "audit new_status", STATUSES)
        require_version(event["version"], "audit version")
        require_string(event["timestamp"], "audit timestamp")
        require_string(event["reason"], "audit reason")


def validate_record(record, expected_id=None):
    if not isinstance(record, dict):
        raise CLIError("record must be a JSON object")
    if set(record) != RECORD_FIELDS:
        extra = sorted(set(record) - RECORD_FIELDS)
        missing = sorted(RECORD_FIELDS - set(record))
        details = []
        if extra:
            details.append("unexpected fields: " + ", ".join(extra))
        if missing:
            details.append("missing fields: " + ", ".join(missing))
        raise CLIError("invalid record schema (" + "; ".join(details) + ")")
    if type(record["schema_version"]) is not int or record["schema_version"] != SCHEMA_VERSION:
        raise CLIError("schema_version must be integer 1")
    require_safe_id(record["id"])
    if expected_id is not None and record["id"] != expected_id:
        raise CLIError("record id does not match filename")
    require_goal_id(record["goal_id"])
    require_choice(record["kind"], "kind", KINDS)
    if record["parent_id"] is not None:
        require_safe_id(record["parent_id"], "parent_id")
    for field in ("title", "owner", "authority", "budget", "updated_at"):
        require_string(record[field], field)
    if record["scope"] != expected_scope(record["goal_id"]):
        raise CLIError("scope does not match goal_id")
    require_choice(record["status"], "status", STATUSES)
    for field in LIST_FIELDS:
        require_list_of_strings(record[field], field)
    if any(not item.strip() for item in record["evidence"]):
        raise CLIError("evidence entries must be non-empty pointers")
    for field in SCALAR_PROGRESS_FIELDS:
        require_string(record[field], field, nonempty=False)
    require_version(record["version"])
    validate_audit(record["audit"])
    if record["status"] == "completed" and not record["evidence"]:
        raise CLIError("completed records require non-empty evidence")
    return record


def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        raise CLIError(f"file not found: {path}")
    except (OSError, json.JSONDecodeError) as exc:
        raise CLIError(f"invalid JSON file {path}: {exc}")


def merge_unique(old, new):
    result = list(old)
    for item in new:
        if item not in result:
            result.append(item)
    return result


class Store:
    def __init__(self, root):
        self.root = Path(root).expanduser().resolve()
        self.records_dir = self.root / "records"
        self.lock_path = self.root / ".goal_work.lock"

    def record_path(self, record_id):
        require_safe_id(record_id)
        return self.records_dir / f"{record_id}.json"

    def ensure_for_write(self):
        try:
            self.records_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise CLIError(f"cannot create store: {exc}")

    @contextmanager
    def lock(self, write=False):
        if write:
            self.ensure_for_write()
        elif (
            not self.root.exists()
            or not self.records_dir.exists()
            or not self.lock_path.exists()
        ):
            # Keep read-only checks non-mutating. If no lock file exists, the
            # caller gets a best-effort atomic-file read, not a leased snapshot.
            yield
            return
        try:
            with open(self.lock_path, "a+" if write else "r", encoding="utf-8") as lock_handle:
                fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX if write else fcntl.LOCK_SH)
                try:
                    yield
                finally:
                    fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)
        except OSError as exc:
            raise CLIError(f"cannot lock store: {exc}")

    def read_record(self, record_id):
        path = self.record_path(record_id)
        if not path.is_file():
            raise CLIError(f"record not found: {record_id}")
        record = load_json(path)
        return validate_record(record, expected_id=record_id)

    def read_all(self):
        if not self.records_dir.is_dir():
            return []
        records = []
        try:
            paths = sorted(self.records_dir.glob("*.json"))
        except OSError as exc:
            raise CLIError(f"cannot read records directory: {exc}")
        for path in paths:
            record_id = path.name[:-5]
            if not is_safe_id(record_id):
                raise CLIError(f"invalid record filename: {path.name}")
            records.append(validate_record(load_json(path), expected_id=record_id))
        return records

    def write_atomic(self, record):
        path = self.record_path(record["id"])
        payload = json.dumps(record, sort_keys=True, indent=2) + "\n"
        fd, temporary = tempfile.mkstemp(prefix=f".{record['id']}.", suffix=".tmp", dir=self.records_dir)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        except OSError as exc:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise CLIError(f"cannot write record: {exc}")


def validate_parent_cycles(records_by_id):
    """Reject parent cycles before any ancestry or descendant traversal."""
    state = {}
    for start_id in records_by_id:
        if state.get(start_id) == 2:
            continue
        current_id = start_id
        trail = []
        while current_id is not None and current_id in records_by_id:
            mark = state.get(current_id, 0)
            if mark == 1:
                raise CLIError("record graph contains a cycle")
            if mark == 2:
                break
            state[current_id] = 1
            trail.append(current_id)
            current_id = records_by_id[current_id]["parent_id"]
        for record_id in trail:
            state[record_id] = 2


def validate_parent_graph(record, records_by_id):
    parent_id = record["parent_id"]
    kind = record["kind"]
    if kind == "project":
        if parent_id is not None:
            raise CLIError("project records must be roots with parent_id null")
        return
    if parent_id is None:
        raise CLIError(f"{kind} records require a parent_id")
    parent = records_by_id.get(parent_id)
    if parent is None:
        raise CLIError(f"parent record does not exist: {parent_id}")
    if parent["goal_id"] != record["goal_id"]:
        raise CLIError("parent and child must have the same goal_id")
    if parent["kind"] not in {"project", "subgoal"}:
        raise CLIError("parent must be a project or subgoal")


def reject_terminal_ancestors(record, records_by_id):
    ancestor_id = record["parent_id"]
    while ancestor_id is not None:
        ancestor = records_by_id.get(ancestor_id)
        if ancestor is None:
            raise CLIError(f"parent record does not exist: {ancestor_id}")
        if ancestor["status"] in TERMINAL_STATUSES:
            raise CLIError("terminal ancestor blocks new descendant records")
        ancestor_id = ancestor["parent_id"]


def validate_active_ancestors(record, records_by_id):
    if record["status"] not in {"ready", "active"}:
        return
    ancestor_id = record["parent_id"]
    while ancestor_id is not None:
        ancestor = records_by_id.get(ancestor_id)
        if ancestor is None:
            raise CLIError(f"parent record does not exist: {ancestor_id}")
        if ancestor["status"] != "active":
            raise CLIError("nonactive ancestor blocks ready/active descendant work")
        ancestor_id = ancestor["parent_id"]


def build_children_index(records_by_id):
    children_by_parent = {record_id: [] for record_id in records_by_id}
    for record in records_by_id.values():
        parent_id = record["parent_id"]
        if parent_id is not None:
            children_by_parent[parent_id].append(record)
    return children_by_parent


def parent_first_order(records_by_id):
    processed = set()
    order = []
    for start_id in records_by_id:
        if start_id in processed:
            continue
        chain = []
        current_id = start_id
        while current_id not in processed:
            chain.append(current_id)
            parent_id = records_by_id[current_id]["parent_id"]
            if parent_id is None:
                break
            current_id = parent_id
        for record_id in reversed(chain):
            processed.add(record_id)
            order.append(record_id)
    return order


def validate_parent_transition(record, records_by_id, require_all_resolved=False, children_by_parent=None):
    if record["status"] in {"ready", "active"}:
        return
    if children_by_parent is None:
        children_by_parent = build_children_index(records_by_id)
    descendants = list(children_by_parent[record["id"]])
    while descendants:
        descendant = descendants.pop()
        if require_all_resolved:
            invalid = descendant["status"] not in TERMINAL_STATUSES | {"unknown"}
            message = "nonterminal descendants must be reconciled before terminal parent transition"
        else:
            invalid = descendant["status"] in {"ready", "active"}
            message = "ready/active descendants must be reconciled before parent leaves ready/active state"
        if invalid:
            raise CLIError(message)
        descendants.extend(children_by_parent[descendant["id"]])


def validate_graph(records):
    records_by_id = {record["id"]: record for record in records}
    if len(records_by_id) != len(records):
        raise CLIError("duplicate record id")
    validate_parent_cycles(records_by_id)
    for record in records:
        validate_parent_graph(record, records_by_id)

    children_by_parent = build_children_index(records_by_id)
    order = parent_first_order(records_by_id)
    active_ancestor_ok = {}
    has_running_descendant = {}
    has_unresolved_descendant = {}
    for record_id in order:
        record = records_by_id[record_id]
        parent_id = record["parent_id"]
        active_ancestor_ok[record_id] = parent_id is None or (
            records_by_id[parent_id]["status"] == "active"
            and active_ancestor_ok[parent_id]
        )
        if record["status"] in {"ready", "active"} and not active_ancestor_ok[record_id]:
            raise CLIError("nonactive ancestor blocks ready/active descendant work")

    for record_id in reversed(order):
        record = records_by_id[record_id]
        running = False
        unresolved = False
        for child in children_by_parent[record_id]:
            running = running or child["status"] in {"ready", "active"} or has_running_descendant[child["id"]]
            unresolved = unresolved or child["status"] not in TERMINAL_STATUSES | {"unknown"} or has_unresolved_descendant[child["id"]]
        has_running_descendant[record_id] = running
        has_unresolved_descendant[record_id] = unresolved
        if record["status"] in {"ready", "active"}:
            continue
        if record["status"] in TERMINAL_STATUSES and unresolved:
            raise CLIError("nonterminal descendants must be reconciled before terminal parent transition")
        if record["status"] not in TERMINAL_STATUSES and running:
            raise CLIError("ready/active descendants must be reconciled before parent leaves ready/active state")


def make_record(data):
    if not isinstance(data, dict):
        raise CLIError("create input must be a JSON object")
    extra = set(data) - CREATE_FIELDS
    if extra:
        raise CLIError("unexpected create fields: " + ", ".join(sorted(extra)))
    for field in ("id", "goal_id", "kind", "title", "owner", "authority"):
        if field not in data:
            raise CLIError(f"missing required create field: {field}")
    require_safe_id(data["id"])
    require_goal_id(data["goal_id"])
    require_choice(data["kind"], "kind", KINDS)
    parent_id = data.get("parent_id")
    if parent_id is not None:
        require_safe_id(parent_id, "parent_id")
    for field in ("title", "owner", "authority"):
        require_string(data[field], field)
    budget = data.get("budget", "unspecified")
    require_string(budget, "budget")
    values = {field: data.get(field, []) for field in LIST_FIELDS}
    for field, value in values.items():
        require_list_of_strings(value, field)
    scalar_values = {field: data.get(field, "") for field in SCALAR_PROGRESS_FIELDS}
    for field, value in scalar_values.items():
        require_string(value, field, nonempty=False)
    status = data.get("status", "proposed")
    require_choice(status, "status", STATUSES)
    if data["kind"] == "task" and status != "proposed":
        raise CLIError("new task records must start in proposed status")
    scope = expected_scope(data["goal_id"])
    if "scope" in data and data["scope"] != scope:
        raise CLIError("scope is fixed by goal_id")
    record = {
        "schema_version": SCHEMA_VERSION,
        "id": data["id"],
        "goal_id": data["goal_id"],
        "kind": data["kind"],
        "parent_id": parent_id,
        "title": data["title"],
        "scope": scope,
        "status": status,
        "owner": data["owner"],
        "authority": data["authority"],
        "budget": budget,
        "checkpoint": scalar_values["checkpoint"],
        "next_action": scalar_values["next_action"],
        "acceptance": values["acceptance"],
        "evidence": values["evidence"],
        "artifacts": values["artifacts"],
        "uncertainties": values["uncertainties"],
        "version": 1,
        "updated_at": now_utc(),
        "audit": [],
    }
    return validate_record(record)


def create_record(store, input_path):
    data = load_json(input_path)
    record = make_record(data)
    with store.lock(write=True):
        path = store.record_path(record["id"])
        if path.exists():
            raise CLIError(f"record already exists: {record['id']}")
        records = store.read_all() if store.records_dir.exists() else []
        records_by_id = {item["id"]: item for item in records}
        validate_parent_cycles(records_by_id)
        validate_parent_graph(record, records_by_id)
        reject_terminal_ancestors(record, records_by_id)
        validate_active_ancestors(record, records_by_id)
        candidate_records = records + [record]
        validate_graph(candidate_records)
        store.write_atomic(record)
    return record


def update_record(store, record_id, expected_version, patch_path):
    require_safe_id(record_id)
    require_version(expected_version, "expected-version")
    patch = load_json(patch_path)
    if not isinstance(patch, dict):
        raise CLIError("update patch must be a JSON object")
    extra = set(patch) - PATCH_FIELDS
    if extra:
        raise CLIError("unexpected update fields: " + ", ".join(sorted(extra)))
    if not patch:
        raise CLIError("update patch must not be empty")
    if "reason" in patch:
        require_string(patch["reason"], "reason")
    reason = patch.get("reason")
    with store.lock(write=True):
        current = store.read_record(record_id)
        if current["version"] != expected_version:
            raise CLIError(
                f"version conflict: expected {expected_version}, current {current['version']}"
            )
        if current["status"] in TERMINAL_STATUSES and not set(patch).issubset({"evidence", "uncertainties", "reason"}):
            raise CLIError("terminal records allow evidence/uncertainty annotations only")
        records_by_id = {record["id"]: record for record in store.read_all()}
        validate_parent_cycles(records_by_id)
        updated = dict(current)
        previous_status = current["status"]
        for field in PATCH_FIELDS - {"status", "reason", "evidence", "uncertainties"}:
            if field in patch:
                if field in LIST_FIELDS:
                    require_list_of_strings(patch[field], field)
                else:
                    require_string(patch[field], field, nonempty=field not in SCALAR_PROGRESS_FIELDS)
                updated[field] = patch[field]
        for field in ("evidence", "uncertainties"):
            if field in patch:
                require_list_of_strings(patch[field], field)
                updated[field] = merge_unique(current[field], patch[field])
        if "status" in patch:
            require_choice(patch["status"], "status", STATUSES)
            if previous_status in TERMINAL_STATUSES and patch["status"] != previous_status:
                raise CLIError("terminal records cannot change status")
            if (
                current["kind"] == "task"
                and patch["status"] != previous_status
                and patch["status"] not in TASK_TRANSITIONS[previous_status]
            ):
                raise CLIError(
                    f"invalid task status transition: {previous_status} -> {patch['status']}"
                )
            updated["status"] = patch["status"]
        if updated["status"] == "completed" and not updated["evidence"]:
            raise CLIError("completed records require non-empty evidence")
        if previous_status in {"ready", "active"} and updated["status"] not in {"ready", "active"}:
            validate_parent_transition(
                updated, records_by_id, require_all_resolved=updated["status"] in TERMINAL_STATUSES
            )
        validate_active_ancestors(updated, records_by_id)
        updated["version"] = current["version"] + 1
        updated["updated_at"] = now_utc()
        updated["audit"] = list(current["audit"])
        updated["audit"].append({
            "previous_status": previous_status,
            "new_status": updated["status"],
            "version": updated["version"],
            "timestamp": updated["updated_at"],
            "reason": reason or ("status changed" if previous_status != updated["status"] else "record updated"),
        })
        validate_record(updated)
        candidate_records = [
            updated if record["id"] == record_id else record
            for record in records_by_id.values()
        ]
        validate_graph(candidate_records)
        store.write_atomic(updated)
    return updated


def package_check(store, record_id, completion=False):
    """Preflight a task package; this checks structure, not semantic truth or authority."""
    require_safe_id(record_id)
    with store.lock(write=False):
        records = store.read_all()
        validate_graph(records)
    records_by_id = {record["id"]: record for record in records}
    record = records_by_id.get(record_id)
    if record is None:
        raise CLIError(f"record not found: {record_id}")
    if record["kind"] != "task":
        raise CLIError("package-check requires a task record")
    expected_status = "needs_review" if completion else "ready"
    if record["status"] != expected_status:
        stage = "completion review" if completion else "ready"
        raise CLIError(f"package-check requires status {expected_status} for {stage}; got {record['status']}")

    fields = {}
    labels = {"inputs", "deliverable", "write scope", "dependencies"}
    for line in record["checkpoint"].splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        normalized = " ".join(key.strip().lower().split())
        if normalized in labels:
            if normalized in fields:
                raise CLIError(f"package contract repeats field: {normalized}")
            fields[normalized] = value.strip()
    for label in ("inputs", "deliverable", "write scope", "dependencies"):
        if not fields.get(label):
            raise CLIError(f"package contract missing non-empty {label.title()} field in checkpoint")
    for label in ("inputs", "deliverable", "write scope"):
        if is_placeholder_text(fields[label]):
            raise CLIError(f"package contract {label} must be stated, not a placeholder")
    if not record["acceptance"] or any(
        not item.strip() or is_placeholder_text(item) for item in record["acceptance"]
    ):
        raise CLIError("package contract requires concrete, non-placeholder acceptance checks")
    if not record["authority"].strip() or is_placeholder_text(record["authority"]):
        raise CLIError("package contract requires a concrete, non-placeholder authority grant")
    if not record["next_action"].strip() or is_placeholder_text(record["next_action"]):
        raise CLIError("package contract requires one concrete, non-placeholder next_action")

    dependency_text = fields["dependencies"]
    if dependency_text.lower() == "none":
        dependencies = []
    else:
        dependency_parts = dependency_text.split(",")
        if any(not part.strip() for part in dependency_parts):
            raise CLIError("dependencies contain an empty ID; use 'none' or comma-separated task record IDs")
        dependencies = [part.strip() for part in dependency_parts]
        if len(set(dependencies)) != len(dependencies):
            raise CLIError("dependency IDs must not be repeated")
        for dependency_id in dependencies:
            require_safe_id(dependency_id, "dependency id")
            dependency = records_by_id.get(dependency_id)
            if dependency is None:
                raise CLIError(f"dependency record not found: {dependency_id}")
            if dependency_id == record_id:
                raise CLIError("a package cannot depend on itself")
            if dependency["goal_id"] != record["goal_id"]:
                raise CLIError(f"dependency belongs to a different goal: {dependency_id}")
            if dependency["kind"] != "task":
                raise CLIError(f"dependency must reference a task record: {dependency_id}")
            if dependency["status"] != "completed":
                raise CLIError(f"dependency is not completed: {dependency_id}")

    if completion and not record["evidence"]:
        raise CLIError("completion review requires evidence pointers")
    return {
        "ok": True,
        "valid": True,
        "id": record_id,
        "stage": "completion_review" if completion else "ready",
        "dependencies": dependencies,
        "budget": record["budget"],
        "evidence_verified": False if completion else None,
        "human_checks_required": [
            "Confirm the stated authority actually covers the proposed actions.",
            "Judge whether the output and acceptance checks are useful and sufficient.",
            "Assess whether the full package fits the available budget; 'unspecified' is not a cap.",
            "Inspect the referenced evidence/artifacts; structural validation does not prove them.",
        ],
    }


def check_store(store):
    if not store.records_dir.exists():
        return 0
    with store.lock(write=False):
        records = store.read_all()
        validate_graph(records)
    return len(records)


def parser():
    class JSONArgumentParser(argparse.ArgumentParser):
        def error(self, message):
            raise CLIError(message)

    result = JSONArgumentParser(
        prog="goal_work.py",
        description="Validate and update profile-local goal/project/task work records.",
        epilog=(
            "Records are independent JSON files under ROOT/records. Updates require an "
            "expected version and use a stable store lock plus atomic replacement."
        ),
    )
    result.add_argument("--root", default=None, metavar="STORE_DIR", help="store directory (default: $HERMES_HOME/goals/work)")
    commands = result.add_subparsers(dest="command", required=True)

    create = commands.add_parser("create", help="create a record from a JSON input file")
    create.add_argument("--input", required=True, metavar="FILE")

    update = commands.add_parser("update", help="optimistically update a record")
    update.add_argument("id")
    update.add_argument("--expected-version", required=True, type=int, metavar="N")
    update.add_argument("--patch", required=True, metavar="FILE")

    show = commands.add_parser("show", help="show one record")
    show.add_argument("id")

    listing = commands.add_parser("list", help="list records")
    listing.add_argument("--goal", type=int, choices=(1, 2, 3), default=None, metavar="1|2|3")

    commands.add_parser("check", help="validate record schemas and the parent graph")

    package = commands.add_parser("package-check", help="preflight a task package contract without writing")
    package.add_argument("id", help="task record ID")
    package.add_argument(
        "--completion", action="store_true",
        help="check a needs_review package has evidence pointers before human acceptance",
    )
    return result


def run(args):
    hermes_home = os.environ.get("HERMES_HOME", str(Path.home() / ".hermes"))
    root = args.root or str(Path(hermes_home) / "goals" / "work")
    store = Store(root)
    if args.command == "create":
        return {"ok": True, "record": create_record(store, args.input)}
    if args.command == "update":
        return {"ok": True, "record": update_record(store, args.id, args.expected_version, args.patch)}
    if args.command == "show":
        with store.lock(write=False):
            return {"ok": True, "record": store.read_record(args.id)}
    if args.command == "list":
        with store.lock(write=False):
            records = store.read_all()
        if args.goal is not None:
            records = [record for record in records if record["goal_id"] == args.goal]
        return {"ok": True, "records": sorted(records, key=lambda record: record["id"])}
    if args.command == "check":
        return {"ok": True, "valid": True, "count": check_store(store)}
    if args.command == "package-check":
        return package_check(store, args.id, completion=args.completion)
    raise CLIError("unknown command")


def main(argv=None):
    try:
        args = parser().parse_args(argv)
        payload = run(args)
        print(json.dumps(payload, sort_keys=True))
        return 0
    except CLIError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, sort_keys=True))
        return 1
    except OSError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, sort_keys=True))
        return 1


if __name__ == "__main__":
    sys.exit(main())
