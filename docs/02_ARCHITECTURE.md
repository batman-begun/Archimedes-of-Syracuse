# 02 — Controller, runtime and verification architecture

**Status:** Slice A/B offline contract. No live runtime, external network, real money, profile or automatic scheduler is authorized.

## Control-flow invariant

The controller owns three distinct gates. A due event does not itself authorize inference; a model proposal does not authorize an effect. Every transition is durable and checked against current operator-owned policy.

```mermaid
flowchart TD
  E[Operator submits event] --> C[Controller validates event]
  C --> D[(SQLite durable run state)]
  D -->|ACTIVE + eligible + budget reserved| A[Admission for one inference attempt]
  A --> H[Hermes adapter or deterministic test double]
  H --> P[Schema-checked proposal]
  P --> C
  C -->|Current policy + allowlisted fixture tool + budget| I[Persist action intent]
  I --> T[Fixture transport]
  T --> R[Durable receipt]
  R --> V[Independent deterministic verifier]
  V --> D
  D --> O[Verified outcome / draft / blocked]
  X[Pause, stop, expire, revoke] --> D
  D -->|all later admissions rejected| C
```

P0/B never installs HeartBeat and never receives autonomous wake events. The event source is the operator/test CLI. If HeartBeat is considered later, a scheduled wake must first arrive as an event that the controller admits. If the installed integration injects a model turn directly into Hermes before controller admission, keep automatic wake disabled; quiet-hours or message-delivery controls are not a compute gate.

## Three separately owned permissions

| Gate | Question | P0 owner and enforcement |
|---|---|---|
| Event admission | Is this event known, unique, in-scope and still timely? | Controller transaction in SQLite |
| Inference admission | May this run spend one request now? | Controller checks ACTIVE state, expiry, policy epoch and bucket, then durably reserves one attempt **before** invoking the model adapter |
| Tool/effect admission | May this exact proposal cause this exact effect? | Controller rechecks ACTIVE state, policy epoch, stage, tool allowlist, approval requirement and separate tool budget; persists an intent before handing it to a fixture-only transport |

The deterministic model adapter has no network or Hermes tools. Its structured response is untrusted proposal data: it cannot modify policy, stage, budget, approval or operator state. Slice C needs one selected Hermes model/endpoint and minimum toolset, after explicit review. `pre_api_request` / `pre_auxiliary_call` observer hooks are telemetry, not a dispatch barrier; a request cap must be enforced on the actual path immediately before transmission.

## Operator control and in-flight work

The operator owns goal, run state, expiry, capability stage, policy version, quotas, reservations, approvals, resume and stop. Policy is immutable within a run; agents cannot edit it. Pause blocks new inference and effect admission; resuming a paused run requires an explicit operator command. Stop is terminal. Expiry or revocation blocks new admission. These transitions increment a control epoch used to invalidate a response from an older in-flight turn.

After pause/stop/revoke has been acknowledged, no new inference or effect may be admitted. A model request already transmitted cannot be recalled and its cost/outcome can be uncertain; record it without treating a late response as an actionable proposal. An effect already admitted and transmitted may finish. Record its intent and reconcile its receipt; do not initiate a follow-on effect. Stop must not falsely claim cancellation of an already-running external operation.

## Durable state and state machine

Use Python standard library `sqlite3`, one-writer transactions (`BEGIN IMMEDIATE`) and an operator-started fake clock. Database state and fixture artifacts are outside Git by default. Git contains code, policy/spec, tests and synthetic fixtures only.

A run carries `run_id`, immutable policy/version, `ACTIVE|PAUSED|STOPPED|EXPIRED|BLOCKED`, control epoch, expiry, total inference attempts admitted, flexible attempts admitted, reserved own-time attempts, tool attempts, and next step. Events have stable `event_id`, run ID, type, eligibility, sequence, status and response/result provenance. Action intents have stable `intent_id`, immutable payload/hash, admission epoch and `PENDING|DISPATCHED|RECONCILE|VERIFIED|BLOCKED|REJECTED` state. Receipts are stored by the fixture transport independently of the controller checkpoint so a reopened process can read them back.

Expected event path:

```text
PENDING -> ADMITTED -> INFERENCE_RESERVED -> PROPOSAL_RECORDED
         -> NOOP | DRAFT | EFFECT_INTENT -> DISPATCHED
         -> VERIFIED | RECONCILE | BLOCKED
```

Terminal/no-action outcomes include `NOOP`, `SKIPPED`, `UNAVAILABLE`, `REJECTED` and `EXPIRED`. Replaying an `event_id` must not create another claim, inference admission or effect. A missing or ambiguous receipt never proves success or failure: hold the run as `BLOCKED` until a receipt can be independently read or an operator resolves it. Recovery only resumes reconciliation from committed state; it never blindly resends an uncertain effect.

## Budget and own-time reservation

P0 charges one fixture attempt per inference dispatch (including simulated retry/auxiliary attempts); reserve the unit before calling the mock transport. This is a deterministic contract, not a claim about a live provider's billing. Tool effects use a separate counter. Example acceptance fixture: five total inference admissions, four flexible admissions, one separately reserved own-time admission, and a small separate tool cap. Numbers are synthetic configuration values only.

At run creation, reserve a bounded own-time slot and its inference/tool allowance **before** assigning flexible capacity to obligations or opportunity work. Obligation/opportunity events cannot borrow from this reservation. Record `reserved`, `offered`, `used`, `skipped` and `unavailable` as distinct slot outcomes. An offered slot is used only when an own-time turn is actually admitted; abstention is `skipped` and is not a completed own-time inference. If stop, expiry, provider unavailability or revocation prevents the slot, record `unavailable`; do not move its reservation to revenue work. The offline contract simulates this reservation; it does not yet enforce any HeartBeat native own-time cadence.

## Proposal, intent, receipt and verification

The model may return only schema-valid structured proposals. An obligation proposal can request one allowlisted local fixture artifact. The controller validates the proposal and current policy, persists a unique intent and tool-budget reservation, then calls the fixture transport. The transport performs an idempotent, confined local effect and emits a durable receipt containing the intent ID, artifact path and content digest. A deterministic verifier independently re-reads the receipt, validates its intent/hash/scope and checks the artifact bytes before marking the event `VERIFIED`.

A model claim such as `completed: true`, a tool return string, or a file without its matching receipt is not proof. A simulated opportunity remains `DRAFT`; a simulated ledger receipt is explicitly `SYNTHETIC` and never counts as earned/settled income.

## Fault and recovery contract

- No-op/ineligible event: log it; admit zero inference attempts.
- Duplicate event, including near-simultaneous processes: return the same durable claim/result; at most one inference and one effect.
- Budget exhausted: reject before model/tool transport; no late fallback or automatic rollover.
- Pause/stop/revoke/expiry: reject new inference and effects before transport; stale in-flight model responses cannot authorize tools.
- Crash after intent but before effect: reopen DB and inspect receipt; absent receipt means `BLOCKED`, no resend.
- Crash after effect/receipt but before checkpoint: reopen DB, read same receipt, verify once; do not repeat the effect.
- Unknown provider/effect outcome: block and reconcile or ask operator; do not fabricate completion or spend.

## Later adapters

HeartBeat 2.0 may supply initiative/scheduling but does not own the Archimedes run state or controller admission. Wake turns inherit Hermes conversation tools. Therefore only connect it after proving a pre-inference admission path (or a genuine equivalent gate at the model dispatch boundary) and a separate pre-tool gate; otherwise keep operator-triggered execution. Compare the external controller against Hermes native session resume before retaining duplicate continuity machinery. Start with existing Hermes sessions/compaction/memory; only add Elephant–Goldfish, context optimizations, MCP/Code Mode or extra workers after measured need.

## Slice A/B handoff and baseline

The local `kickoff/archimedes-p0` worktree starts at reviewed PR head `24c04ef55e85f30948c075115ea5af497395d634`. P0 uses the standard library, SQLite, fake clock, deterministic model/tool doubles, synthetic data and a manual event CLI. No HeartBeat, live Hermes model, credentials, network, market source or real-world effect is in scope. The detailed synthetic fixture, fault matrix and command-level acceptance criteria are in [protocol](04_EXPERIMENT_PROTOCOL.md).

The baseline is Hermes native session resume compared with Hermes plus controller/state, under identical model/version, event stream, toolset, budget and fault injections. Disable scheduled wakes in both arms to isolate checkpointing. Add HeartBeat as a distinct arm only if scheduler effects are the question and dispatch demonstrably passes controller admission. Do not count a successful demo as evidence of improved continuity or livelihood.

## External review materials

This Slice A/B update uses the founder-provided `ARCHIMEDES_Hermes_Desktop_Kickoff.md`. The linked Architecture Memo v0.3 is not in the repository and was not independently inspected; do not treat it as loaded context.
