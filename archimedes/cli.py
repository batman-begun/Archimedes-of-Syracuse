"""Operator-stepped CLI for the offline prototype."""

import argparse
import json
from pathlib import Path
import uuid

from archimedes.controller import Controller
from archimedes.model import ModelDouble
from archimedes.tool import FixtureTool
from archimedes.verifier import ReceiptVerifier


DEFAULT_DB = Path.home() / ".hermes" / "archimedes" / "runtime.sqlite3"
EVENT_KINDS = ("obligation", "opportunity", "own_time")


def _runtime_paths(db_path, fixture_dir, run_id):
    db = Path(db_path).expanduser()
    fixture = Path(fixture_dir).expanduser() if fixture_dir else db.parent / "fixtures" / run_id
    return db, fixture


def _print(value):
    print(json.dumps(value, sort_keys=True, indent=2))


def build_parser():
    parser = argparse.ArgumentParser(prog="archimedes", description="Offline Archimedes controller fixture")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init-run", help="create an operator-owned synthetic run")
    init_parser.add_argument("--db", default=str(DEFAULT_DB))
    init_parser.add_argument("--run-id", required=True)
    init_parser.add_argument("--max-attempts", type=int, default=5)
    init_parser.add_argument("--own-time-reserve", type=int, default=1)
    init_parser.add_argument("--tool-budget", type=int, default=3)
    init_parser.add_argument("--expires-at", type=float)

    event_parser = subparsers.add_parser("run-event", help="manually submit one synthetic event")
    event_parser.add_argument("--db", default=str(DEFAULT_DB))
    event_parser.add_argument("--fixture-dir")
    event_parser.add_argument("--run-id", required=True)
    event_parser.add_argument("--event-id", required=True)
    event_parser.add_argument("--kind", choices=EVENT_KINDS, required=True)
    event_parser.add_argument("--ineligible", action="store_true")
    event_parser.add_argument("--model-delay", type=float, default=0.0,
                              help="test-only delay for duplicate-dispatch acceptance")
    event_parser.add_argument("--crash-after", choices=("effect", "receipt"),
                              help="inject a synthetic crash for recovery tests")

    status_parser = subparsers.add_parser("status", help="show durable run state")
    status_parser.add_argument("--db", default=str(DEFAULT_DB))
    status_parser.add_argument("--run-id", required=True)

    reconcile_parser = subparsers.add_parser("reconcile", help="read and verify a durable fixture receipt")
    reconcile_parser.add_argument("--db", default=str(DEFAULT_DB))
    reconcile_parser.add_argument("--fixture-dir")
    reconcile_parser.add_argument("--intent-id", required=True)

    demo_parser = subparsers.add_parser("demo", help="run the synthetic obligation/opportunity/own-time fixture")
    demo_parser.add_argument("--db", default=str(DEFAULT_DB))
    demo_parser.add_argument("--fixture-dir")
    demo_parser.add_argument("--run-id", default="demo-" + uuid.uuid4().hex[:12])
    demo_parser.add_argument("--max-attempts", type=int, default=5)
    demo_parser.add_argument("--own-time-reserve", type=int, default=1)
    demo_parser.add_argument("--tool-budget", type=int, default=3)

    for action in ("pause", "resume", "stop"):
        action_parser = subparsers.add_parser(action, help="operator lifecycle control")
        action_parser.add_argument("--db", default=str(DEFAULT_DB))
        action_parser.add_argument("--run-id", required=True)
        if action == "resume":
            action_parser.add_argument("--review-id")

    revoke_parser = subparsers.add_parser("revoke", help="operator terminal revoke")
    revoke_parser.add_argument("--db", default=str(DEFAULT_DB))
    revoke_parser.add_argument("--run-id", required=True)
    revoke_parser.add_argument("--reason", required=True)

    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    controller = Controller(args.db)

    if args.command == "init-run":
        _print(controller.initialize_run(
            args.run_id, max_attempts=args.max_attempts,
            own_time_reserve=args.own_time_reserve, tool_budget=args.tool_budget,
            expires_at=args.expires_at,
        ))
        return 0

    if args.command == "run-event":
        db, fixture_dir = _runtime_paths(args.db, args.fixture_dir, args.run_id)
        tool = FixtureTool(fixture_dir)
        result = controller.process_event(
            args.run_id, args.event_id, args.kind, eligible=not args.ineligible,
            model=ModelDouble(delay=args.model_delay), tool=tool,
            verifier=ReceiptVerifier(fixture_dir), crash_after=args.crash_after,
        )
        _print(result)
        return 0

    if args.command == "status":
        _print(controller.get_run(args.run_id))
        return 0

    if args.command == "reconcile":
        intent = controller._intent_dict_for_internal_use(args.intent_id)
        db, fixture_dir = _runtime_paths(args.db, args.fixture_dir, intent["run_id"])
        _print(controller.reconcile_intent(
            args.intent_id, FixtureTool(fixture_dir), ReceiptVerifier(fixture_dir)
        ))
        return 0

    if args.command == "demo":
        db, fixture_dir = _runtime_paths(args.db, args.fixture_dir, args.run_id)
        controller.initialize_run(
            args.run_id, max_attempts=args.max_attempts,
            own_time_reserve=args.own_time_reserve, tool_budget=args.tool_budget,
        )
        tool = FixtureTool(fixture_dir)
        verifier = ReceiptVerifier(fixture_dir)
        model = ModelDouble()
        events = []
        for event_id, kind in (
            (args.run_id + "-obligation", "obligation"),
            (args.run_id + "-opportunity", "opportunity"),
            (args.run_id + "-own-time", "own_time"),
        ):
            events.append(controller.process_event(
                args.run_id, event_id, kind, model=model, tool=tool, verifier=verifier
            ))
        controller.record_ledger_entry(args.run_id, args.run_id + "-synthetic-receipt",
                                        "SYNTHETIC_RECEIPT", 5000)
        controller.record_ledger_entry(args.run_id, args.run_id + "-owner-funding",
                                        "OWNER_FUNDING", 10000)
        _print({"run_id": args.run_id, "fixture_class": "SYNTHETIC_ONLY",
                "events": events, "run": controller.get_run(args.run_id),
                "ledger_total_cents_including_funding": controller.ledger_total(args.run_id),
                "earned_settled_cents": controller.earned_settled_total(args.run_id),
                "fixture_directory": str(fixture_dir.resolve()),
                "runtime_state_database": str(db.resolve())})
        return 0

    if args.command == "pause":
        _print(controller.pause(args.run_id))
        return 0
    if args.command == "resume":
        _print(controller.resume(args.run_id, review_id=args.review_id))
        return 0
    if args.command == "stop":
        _print(controller.stop(args.run_id))
        return 0
    if args.command == "revoke":
        _print(controller.revoke(args.run_id, args.reason))
        return 0
    return 2
