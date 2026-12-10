# Progress and recovery workflow

## Authority, state and ownership
Canonical goals and SOUL are not work queues or execution grants. For every actual project create a root project record, then optional subgoal/task descendants; keep one owner per record. Record the real task-specific grant and budget (or unspecified), not merely the fact that a tool exists. G3 entries use scope=infrastructure, never owned-time content.

Use bin/goal_work.py for shared progress updates. It validates IDs, parent relationships and goal membership, serializes writes with a stable file lock, rejects stale versions and atomically replaces one record. Before writing, updates also validate the complete candidate record graph so an accepted state change cannot leave parent/descendant relationships invalid. This prevents lost file updates and inconsistent graph writes; it is NOT an authorization engine, OS sandbox, scheduler, transactional external-effect system, or worker lease. `check` validates audit-event shape but does not establish audit-chain consistency or provenance; do not use audit entries alone as evidence that a transition or external effect actually occurred. Do not use raw file writes to bypass these checks. Filesystem access is still the security boundary.

## Lifecycle
New task records start as `proposed`. Task status updates are checked against this graph:

    proposed -> ready | waiting | blocked | stopped | revoked | expired | unknown
    ready -> active | waiting | blocked | stopped | revoked | expired | unknown
    active -> needs_review | waiting | blocked | stopped | revoked | expired | unknown
    waiting -> ready | stopped | revoked | expired | unknown
    blocked -> ready | stopped | revoked | expired | unknown
    needs_review -> active | completed | blocked | stopped | revoked | expired | unknown
    unknown -> needs_review | blocked | stopped | revoked | expired

A task must pass through `needs_review` before `completed`; completion requires non-empty evidence pointers, but a pointer does not prove the evidence correct. A parent/independent reviewer must inspect the referenced artifact against acceptance; never infer child completion, parent completion, settlement or acceptance automatically. `ready`/`active` also require active ancestors. Non-task records retain their existing lifecycle behavior; the task transition map is not a migration or retroactive rewrite of existing audit history.

A nonterminal task may move to `stopped`, `revoked`, or `expired` when that is the observed decision/state. An unknown outcome remains unknown until reconciled; it must not be relabelled completed merely to close work. A stopped/revoked/expired/completed record is terminal: append annotations/evidence without resurrecting it. Use a new, explicitly authorized record with a reference to its predecessor for a future attempt. Existing awareness/checkpoint.json and its operator_stop are not rewritten by the work store.

## Completion-first package v0.1

Use one `task` record as one useful, independently reviewable package—not one tool call or one chat/thread. Split at outcome or uncertainty boundaries; keep minimum verification with the deliverable. Do not multiply tiny records when orientation and coordination cost more than the work.

For package records, preserve schema v1 and put the machine-readable skeleton in `checkpoint` (one field per line):

    Inputs: <paths/source revisions, or none>
    Deliverable: <one useful output>
    Write scope: <allowed paths/effects>
    Dependencies: none | <comma-separated task record IDs>

Also fill `authority` with the actual task-specific grant, `budget` with an actual bound or `unspecified`, `next_action` with one concrete action, and `acceptance` with observable checks. Use `goals/templates/task-package.example.json` as a non-operational example. Never treat a template, status or record as permission.

Before execution, set the task to `ready` only when its parent chain is active, then run:

    python "$HERMES_HOME/goals/bin/goal_work.py" package-check <task-id>

After preflight and the human scope/authority/budget review pass, use a version-checked update to set status `active` immediately before acting. On interruption, write current observed checkpoint and choose `needs_review`, `blocked`, or `unknown` as evidence supports; do not claim completion merely because the turn ended.

The command is a read-only structural preflight. It validates the required package fields, non-placeholder authority/next action, status and dependency references; named dependencies must be same-goal completed task records. It does not determine whether the proposed split is useful, whether authority is valid, whether acceptance is sufficient, whether an action is safe, or whether evidence is true. The executor must judge these before acting. Keep execution sequential with one owner; this version has no lease, automatic dispatcher or general DAG scheduler. Re-read current authority and record state before execution; a new thread does not reset a budget or grant permission.

When a store lock file already exists, the preflight takes a shared lock. If it is absent, the preflight does not create one; it reads atomically replaced record files on a best-effort basis, not as a transactionally consistent snapshot. Re-read state before acting.

After producing the output, update to `needs_review` with actual evidence/artifact pointers and run:

    python "$HERMES_HOME/goals/bin/goal_work.py" package-check <task-id> --completion

Independently inspect the artifact and evidence against the prewritten acceptance checks. The completion check only requires evidence pointers and explicitly reports `evidence_verified: false`; it is not an evaluator. Only after inspection, update the task to `completed` with expected-version. Project/integration acceptance remains separate. If outcome/effect is uncertain, keep `unknown` or `needs_review`, preserve uncertainty, and reconcile before any retry. This v0.1 is a workflow plus a local validator, not a sandbox, authorization engine, runtime iteration cap, scheduler or automatic recovery mechanism.

## Read -> claim scope -> act -> verify -> checkpoint
1. Resolve goal revision/hash; read current record, parent state, applicable operation checkpoint and stop decisions. Resolve material contradictions conservatively before action.
2. Keep one owner per active package; v0.1 executes packages sequentially. If a separately authorized delegate owns one package, pass the exact record/version, authority, allowed actions, stop condition, budget, write target and acceptance; workers sharing outputs need distinct artifacts or isolated worktrees. A file lock protects record updates, not concurrent external actions.
3. Exercise only actual in-scope actions. If an effect is uncertain, preserve evidence before any retry. No automatic replay, spending, outreach, schedule creation or rearm.
4. Independently inspect produced artifacts and checks. Append real evidence and uncertainties; do not manufacture timestamps or outputs.
5. Update with expected-version from the last read. On conflict, reread and reconcile; never blindly retry the stale patch. Audit events preserve status/version transitions. Evidence and uncertainties are retained rather than silently removed.
6. A meaningful learning correction goes in the G2 source-grounded timeline/episode with a source pointer, not only in task progress. No-change work need not generate an episode. Owned-time content need not generate any record.

## CLI
    python "$HERMES_HOME/goals/bin/goal_work.py" create --input /absolute/path/to/new-record.json
    python "$HERMES_HOME/goals/bin/goal_work.py" update task-id --expected-version 1 --patch /absolute/path/to/patch.json
    python "$HERMES_HOME/goals/bin/goal_work.py" list --goal 3
    python "$HERMES_HOME/goals/bin/goal_work.py" check

An optional --root STORE_DIR isolates fixtures; never test conflicts/terminal recovery by mutating the real pilot. Read --help for the installed contract. Templates are non-operational examples, not standing authority. Do not enable a Kanban dispatcher, new daemon or scheduler merely because a queue now exists.
