from __future__ import annotations

import argparse
import json
import os
import uuid
from pathlib import Path
from typing import Any

from .dispatcher import DealDeskDispatcher
from .importer import import_ledgers
from .store import DealDeskStore


DEFAULT_ACCOUNT = os.environ.get("ARCHIMEDES_EMAIL_ACCOUNT", "")
DEFAULT_COLONY_ACCOUNT = os.environ.get("ARCHIMEDES_COLONY_ACCOUNT", "")


def hermes_home() -> Path:
    return Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes")).expanduser()


def state_root() -> Path:
    return hermes_home() / "goals" / "GOAL_1" / "deal-desk"


def default_db() -> Path:
    return state_root() / "pipeline.sqlite3"


def historical_ledgers() -> list[Path]:
    commercial = hermes_home() / "goals" / "GOAL_1" / "commercial"
    return sorted({path for name in ("deal-ledger.json", "pitch-ledger.json", "pipeline-ledger.json")
                   for path in commercial.glob(f"*/{name}")
                   if path.is_file() and not path.is_symlink()})


def _json_output(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2))


def cmd_build(args: argparse.Namespace) -> int:
    store = DealDeskStore(args.db)
    try:
        store.initialize()
        paths = [Path(item) for item in args.source] if args.source else historical_ledgers()
        existing = [path for path in paths if path.is_file()]
        missing = [str(path) for path in paths if not path.is_file()]
        stats: dict[str, Any] = import_ledgers(store, existing)
        stats["source_paths"] = [str(path) for path in existing]
        stats["missing_sources"] = missing
        stats["scheduling"] = "excluded"
        _json_output(stats)
        return 0
    finally:
        store.close()


def cmd_status(args: argparse.Namespace) -> int:
    store = DealDeskStore(args.db)
    try:
        store.initialize()
        _json_output({
            "db": str(args.db),
            "opportunities": store.list_opportunities(),
            "threads": store.list_threads(),
            "pending_events": store.pending_events(),
            "dispatch_runs": store.list_dispatch_runs(),
            "outbound_attempts": store.outbound_attempt_count(),
        })
        return 0
    finally:
        store.close()


def cmd_collect(args: argparse.Namespace) -> int:
    store = DealDeskStore(args.db)
    try:
        store.initialize()
        # Lazy imports keep build/status completely offline and side-effect free.
        from . import colony_adapter, gmail_adapter

        dispatcher = DealDeskDispatcher(store, {
            "gmail": gmail_adapter.collect,
            "colony": colony_adapter.collect,
        })
        result = dispatcher.run(run_id=args.run_id)
        _json_output(result)
        return 0 if result["status"] not in {"failed", "source_error"} else 2
    finally:
        store.close()


def cmd_ack(args: argparse.Namespace) -> int:
    store = DealDeskStore(args.db)
    run_id = args.run_id or f"manual-ack-{uuid.uuid4().hex}"
    try:
        store.initialize()
        for event_id in args.event_id:
            store.ack_event(event_id, run_id)
        _json_output({
            "run_id": run_id,
            "acknowledged": args.event_id,
            "pending_events": store.pending_events(),
            "outbound_attempts": store.outbound_attempt_count(),
        })
        return 0
    finally:
        store.close()


def cmd_dossiers(args: argparse.Namespace) -> int:
    # Reads use SQLite read-only mode and never initialize/mutate the store.
    from . import continuation

    if args.command == "sync-dossiers":
        store = DealDeskStore(args.db)
        try:
            store._require_initialized()
            payload = json.loads(args.input.read_bytes())
            result = continuation.install_dossiers(store.connection, payload, args.evidence_root)
        finally:
            store.close()
    else:
        connection = continuation.open_readonly(args.db)
        try:
            result = (continuation.resume(connection, args.opportunity_id)
                      if args.command == "resume" else continuation.check_dossiers(connection))
        finally:
            connection.close()
    if args.command == "resume" and args.summary:
        for item in result["dossier"]["evidence"]:
            item.pop("content")
    _json_output(result)
    return 0 if result.get("ok", True) else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="deal-desk")
    parser.add_argument("--db", type=Path, default=default_db())
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build", help="import discovered commercial ledgers (not continuation packets)")
    build.add_argument("--source", action="append", default=[])
    build.set_defaults(func=cmd_build)
    status = sub.add_parser("status", help="read the local pipeline index")
    status.set_defaults(func=cmd_status)
    collect = sub.add_parser("collect", help="run one bounded read-only collection pass")
    collect.add_argument("--run-id", default=None)
    collect.set_defaults(func=cmd_collect)
    ack = sub.add_parser("ack", help="acknowledge inspected inbound event IDs; never sends")
    ack.add_argument("event_id", nargs="+", help="stable event IDs from a pending read-only event")
    ack.add_argument("--run-id", default=None)
    ack.set_defaults(func=cmd_ack)
    sync = sub.add_parser("sync-dossiers", help="install reviewed continuation packets with embedded evidence; no sends")
    sync.add_argument("--input", type=Path, required=True)
    sync.add_argument("--evidence-root", type=Path, action="append", required=True,
                      help="explicit allowed source directory; repeat for separate roots")
    sync.set_defaults(func=cmd_dossiers)
    resume = sub.add_parser("resume", help="read one self-contained continuation dossier without chat or source reads")
    resume.add_argument("opportunity_id")
    resume.add_argument("--summary", action="store_true", help="omit bulk evidence bytes; keep evidence inventory")
    resume.set_defaults(func=cmd_dossiers)
    check = sub.add_parser("check-dossiers", help="offline dossier coverage and embedded evidence integrity")
    check.set_defaults(func=cmd_dossiers)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
