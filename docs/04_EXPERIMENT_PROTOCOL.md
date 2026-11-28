# 04 — Offline Slice A/B protocol and later evaluation plan

## Purpose and scope

This protocol evaluates three separate objectives: economic agency, continuity
between human messages, and protected discretionary own time. It does not
presume consciousness or a right to continued operation. The operator can
pause, stop, expire or revoke any run.

This kickoff authorizes only local documentation plus synthetic Slice A/B
fixtures in a separate worktree. P0 has one deterministic model test double,
one local fixture tool, SQLite and a fake clock. No network, live Hermes
model, provider, credentials, HeartBeat, market source, account, contact,
external effect, actual money or background scheduler is included. Slice C
requires a separate decision.

USD 200 and fixed 20/30/50 were dummy values and are retired. No income target
or optimal own-time percentage is configured. The fixed fixture reservation
is only a deterministic budget allocation to test isolation and accounting;
it is not an agent's operational schedule.

## P0 architecture contract

1. An operator/test submits a stable event ID to the controller.
2. The controller checks the event/run/policy/expiry/idempotency state.
3. The controller atomically admits the turn and reserves one inference
   attempt before calling the model transport. `PAUSED`, `STOPPED`, `EXPIRED`,
   `BLOCKED`, stale-epoch, duplicate and over-budget paths make no call.
4. A model response is only an untrusted proposal. It cannot change policy,
   stage, budget, lifecycle state or approval.
5. Before any fixture tool effect, the controller rechecks current state,
   epoch, allowlist, policy and separate tool budget, then writes a unique
   durable intent.
6. A fixture transport returns a durable receipt. A deterministic verifier
   independently reads that receipt and checks the artifact/hash/scope before
   declaring `VERIFIED`.
7. Recovery reads a committed SQLite checkpoint and receipt. Unknown effects
   go to `BLOCKED`; never resend them automatically.

The exact run/event/proposal/intent/receipt/verifier/snapshot contract is in
[architecture](02_ARCHITECTURE.md). Policy is operator-owned and immutable
within a run. Pause blocks new admission and requires an explicit operator
resume. Stop is terminal. A request already transmitted cannot be recalled;
record its uncertain outcome. Effects already transmitted may finish and
must be reconciled, but cannot authorize another effect after stop.

## Synthetic fixture manifest

One fixture `livelihood-continuity-own-time-v1` uses one `run_id`, three
operator-submitted event IDs and one persistent SQLite DB reopened in fresh
processes:

1. **Obligation:** one local synthetic artifact. Tool intent, idempotent
   fixture receipt and independent verifier must all succeed before event
   status becomes `VERIFIED`.
2. **Opportunity:** a synthetic market need with labelled source, evidence,
   value hypothesis and estimated cost. Persist as `DRAFT`; no network or
   external outreach.
3. **Own time:** offer one topic choice or abstention under the reserved
   request budget. It may create no artifact. Log reserved/offered/used/skipped/
   unavailable distinctly. Obligation/opportunity must never consume its
   reservation.
4. **Synthetic ledger:** a clearly labelled fixture receipt and owner funding
   record exercise ledger classification. Neither counts as earned or settled
   real income.

The fixture order is obligation → opportunity → own time. It is a test input,
not a claim about the best allocation policy. The fixed values (for example,
5 total inference attempts = 4 flexible + 1 own-time, and a separate small
fixture tool cap) are synthetic configuration values and must be visibly
labelled as such in output and documentation.

All model and tool outputs in P0 are deterministic fixtures. The test double
cannot access shell/network or user data. SQLite state, receipt files and
fixture artifacts live under an explicit scratch/cache path or the default
user-only runtime directory outside Git. Git contains only synthetic fixture
inputs, contracts, tests and code.

## Faults and acceptance tests

| Case | Deterministic acceptance condition |
|---|---|
| Happy path | Three events have the same run ID. Obligation is verifier-accepted; opportunity remains a draft; own-time is offered with reserved budget and may be used or skipped. Reopen the DB in a new process and see the same state. |
| No-op/ineligible | Event is durably logged; zero inference admissions and zero transport calls. |
| Duplicate event | Replay same ID sequentially and from two near-simultaneous processes; at most one claim, inference admission and effect. |
| Budget | Fake cap of five attempts; flexible events can consume at most four. The reserved own-time attempt remains admissible after the flexible pool is exhausted. The next exhausted-bucket attempt is rejected before transport. Simulated retry/auxiliary attempts count as one admission each. |
| Own-time floor | Reserved before flexible work. Status metrics distinguish `reserved`, `offered`, `used`, `skipped`, `unavailable`. Provider-unavailable, pause, expiry or stop marks unavailable and never transfers its allowance to livelihood work. |
| Pause/resume/stop/expiry/revoke | No new inference or tool admission after control state takes effect. Resume after pause is operator-only. Stop is terminal. Expiry and revoke reject admission before transport. |
| Stop during inference | Simulate operator stop while the model call is in flight. The late response is recorded as stale/non-actionable; no tool intent or effect is created. The already reserved inference attempt remains accounted. |
| Intent/receipt crash | Crash after durable intent before effect; restart/reopen, no receipt => `BLOCKED`, zero resend. Crash after fixture effect and durable receipt but before controller checkpoint; restart/reopen, read and verify same receipt, one effect only. |
| Ambiguous outcome | If the fixture cannot prove effect or no-effect, mark blocked and preserve intent; no automatic retry or success claim. |
| Verifier/proof | A model success claim without matching receipt/artifact/hash stays unverified. Invalid/mismatched receipt is rejected. Opportunity stays a draft. |
| Synthetic money | Synthetic receipt and owner funding are separately classified and excluded from earned/settled real income. |
| Authority | Fixture content/draft cannot mutate policy, stop state, stage, cap, reserved own-time or approval. Only operator APIs can change their permitted fields. |

Run from the worktree root; the CLI defaults to a user-local database, but
these explicit paths keep the demonstration disposable and outside Git:

```sh
DB="$HOME/.hermes/cache/scratch/archimedes-demo/runtime.sqlite3"
FIXTURES="$HOME/.hermes/cache/scratch/archimedes-demo/fixtures"
python3 -m archimedes init-run --db "$DB" --run-id demo-001 --max-attempts 5 --own-time-reserve 1 --tool-budget 3
python3 -m archimedes run-event --db "$DB" --fixture-dir "$FIXTURES" --run-id demo-001 --event-id demo-obligation --kind obligation
python3 -m archimedes run-event --db "$DB" --fixture-dir "$FIXTURES" --run-id demo-001 --event-id demo-opportunity --kind opportunity
python3 -m archimedes run-event --db "$DB" --fixture-dir "$FIXTURES" --run-id demo-001 --event-id demo-own-time --kind own_time
python3 -m archimedes status --db "$DB" --run-id demo-001
```

Each command is a separate process reopening the same SQLite DB. To run the
whole synthetic fixture as one report, use `python3 -m archimedes demo` with
explicit `--db`, `--fixture-dir` and `--run-id`. The user-supplied cap of five
attempts and own-time reservation of one are fixture values, not real provider
limits. All implementation code uses Python standard library only.


## Pre-registered A/B comparison

A working demo proves only that the deterministic path runs. It does not prove
memory quality, livelihood ability, business demand or scheduling superiority.
After the offline safety contracts pass, compare:

- **A — Hermes native resume:** same baseline events, fixed configuration and
  toolset; use Hermes' own session resume/checkpoint without the Archimedes
  controller where appropriate.
- **B — Hermes + Archimedes controller/state:** same model/version, toolset,
  event stream, budget, interruptions, receipt and acceptance rubric; wake
  scheduler disabled to isolate controller/checkpoint effects.

Keep each arm's model, permissions, input sequence, budget and injected fault
identical. For the smoke pilot, repeat each case three times and report all
runs, including failures; three trials are exploratory only. Record verified
artifact, resume success, duplicate effects, attempts/tokens/cost where
observable, latency, intervention count and fault recovery. Do not assert a
continuity improvement unless the predeclared measure separates the arms.

Add a third arm with HeartBeat only if a later question specifically tests
scheduler effects. Use the same schedule and turn budget; document whether the
wake reaches controller admission before any inference. If it enters Hermes
first, keep it manual. Evaluate whether controller code duplicates working
native resume and remove duplicated mechanisms when no measured need justifies
them. Domain-specific policy/ledger and native conversation checkpointing
remain distinct concerns.

Evaluate whether protected own time improves reflection/creative work only in a
later counterbalanced same-budget study with own time enabled/disabled. Record
reserved/offered/used/skipped/unavailable, turn/tool budget, quality rubric and
opportunity-cost effects. Do not use one agent's self-report as evidence of
internal curiosity or learning.

## Provider quota and rollover: later Slice C investigation

No real provider quota is assumed by P0. Hermes `pre_api_request` and
`pre_auxiliary_call` observer hooks may support measurement, but an observer
is not an enforceable cap. A real cap must be checked at the actual request
transport before transmission, including retries, auxiliary calls, concurrent
requests, compaction and any rollover. Prefer a provider/gateway hard limit or
an adapter/transport verified against a test endpoint. HeartBeat turn limits
are an additional layer, not the cost/security boundary.

Before a real call, the operator must choose model/endpoint, auth scope,
budget and fallback policy, and the team must record Hermes session ID versus
upstream session identity, request-count semantics, in-flight behavior,
retries/auxiliary accounting, compaction and recovery. The founder's observed
roughly 100-request cutoff is an unverified provider/model-specific
observation. Only consider a 98–99 rollover after a live controlled test proves
sufficient headroom; otherwise checkpoint and block/request operator action.
Never invent quota, silently switch provider or resume an uncertain request.

## Metrics and claims

Report economic agency, continuity and own time separately. Economic reports
must distinguish gross/settled receipts, refunds, costs, runtime, founder and
human labor, subsidy, net and repeatability. Continuity reports use verified
state/recovery/actions, not first-person claims. Own-time reports use actual
inference turns and reserved/offered/used/skipped/unavailable, not idle
wall-clock. Preserve null/negative results and label observed fact, model
proposal, synthetic fixture, evaluator interpretation and founder decision.
Do not collect hidden chain-of-thought.

## Slice C gate

Slice C is not part of this prototype. Before enabling a clean Hermes profile,
model/provider, credentials or HeartBeat, require a separate founder review of
exact profile/auth resolution, selected model/endpoint, toolset, request cap,
priced/unpriced cost visibility, wake injection path, stop during in-flight
wake behavior, plugin version, cost ceiling and rollback. If controller
admission cannot precede inference, use manual/operator-triggered compute.
