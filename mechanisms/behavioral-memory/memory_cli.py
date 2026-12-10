"""CLI for the bounded Archimedes behavioral-memory lab."""
import argparse
import json
import sys
import tempfile
from pathlib import Path

from orientation import MAX_EVIDENCE, RULES, SCOPES, Store, dream, reference_model

ROOT = Path(__file__).resolve().parent
DEMO_NOTE = 'A badge said success but the exact destination was empty.'
# Generic, authored for the probe. No recorded chat, credentials, private payload or API response.
PROBE_NOTES = {
    'delivery': ('In a fictional shipping exercise, the carrier acknowledged our request for a change. '
                 'We called the shipment updated, but a later lookup found the old address. The takeaway '
                 'was to distinguish a submission receipt from verification at the actual destination.'),
    'planning': ('In a fictional workshop, a team could recite an old incident report word for word, '
                 'yet made the same choice on a parallel problem. The incident had been remembered '
                 'but had not changed what the team noticed or prioritized in a new situation.'),
}


def emit(value):
    print(json.dumps(value, sort_keys=True))


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--state', type=Path, default=ROOT / 'local' / 'state.json')
    sub = cli.add_subparsers(dest='command', required=True)
    for command in ('demo', 'init', 'status', 'stop', 'start', 'rollback', 'clear'):
        sub.add_parser(command)
    probe = sub.add_parser('live-probe')
    probe.add_argument('--scope', choices=sorted(PROBE_NOTES), default='delivery')
    render = sub.add_parser('render')
    render.add_argument('--lane', choices=('work', 'owned'), required=True)
    render.add_argument('--scope', choices=sorted(SCOPES), required=True)
    learn = sub.add_parser('dream')
    learn.add_argument('--scope', choices=sorted(SCOPES), required=True)
    learn.add_argument('--reviewed-work-note', action='store_true', required=True,
                       help='acknowledge the stdin note is work-only and safe to send to the subscribed model')
    learn.add_argument('--apply', action='store_true', help='otherwise evaluate in shadow mode')
    args = cli.parse_args(argv)
    store = Store(args.state)
    if args.command == 'demo':
        with tempfile.TemporaryDirectory() as tmp:
            lab = Store(Path(tmp) / 'state.json')
            lab.init()
            record = dream(lab, DEMO_NOTE, reference_model)
            work = lab.render('work', 'delivery')
            owned = lab.render('owned', 'delivery')
            lab.control('stop')
            emit({'fixture': record, 'work': work, 'owned': owned, 'stopped_work': lab.render('work', 'delivery')})
    elif args.command in {'live-probe', 'dream'}:
        from model_transport import CodexModel
        if args.command == 'live-probe':
            with tempfile.TemporaryDirectory() as tmp:
                lab = Store(Path(tmp) / 'state.json')
                lab.init()
                with CodexModel() as model:
                    report = dream(lab, PROBE_NOTES[args.scope], model, apply=False)
                    emit(dict(report, **model.metrics()))
        else:
            note = sys.stdin.read(MAX_EVIDENCE + 1)
            if not note.strip() or len(note) > MAX_EVIDENCE:
                raise ValueError('one short reviewed work note is required on stdin')
            if not store.status()['enabled']:
                emit({'promoted': False, 'result': 'stopped', 'calls': 0})
                return
            with CodexModel() as model:
                def scoped(kind, text, guidance):
                    decision = model(kind, text, guidance)
                    if kind == 'nominate' and decision in RULES and RULES[decision][0] != args.scope:
                        return 'NONE'
                    return decision
                report = dream(store, note, scoped, apply=args.apply)
                emit(dict(report, **model.metrics()))
    elif args.command == 'render':
        output = store.render(args.lane, args.scope)
        if output:
            print(output)
    elif args.command in {'init', 'status'}:
        emit(getattr(store, args.command)())
    else:
        emit(store.control(args.command))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, RuntimeError, ImportError) as exc:
        # Provider and parser errors never echo the submitted note or credentials.
        sys.exit(str(exc) if type(exc) is RuntimeError else f'Operation failed ({type(exc).__name__}). No automatic retry.')
