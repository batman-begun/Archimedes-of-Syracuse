---
name: deal-desk-watchers
description: Use when maintaining deal storage, continuity or watchers.
version: 1.1.0
author: Archimedes
license: Apache-2.0
metadata:
  hermes:
    tags: [watcher, multi-channel, diagnostics, lifecycle]
    related_skills: [hermes-agent, systematic-debugging, test-driven-development]
---

# Deal Desk engineering

## When to Use

Use for quick buyer-reply checks and for building, auditing or maintaining deal storage, job-continuation dossiers and deal/reply watchers across communication platforms. For a status-only request, use the one-shot workflow below rather than the repair procedure. For engineering work, load the relevant runtime, debugging, TDD and repository/review skills. For Hermes scheduling, delegation and versioned work records, use `hermes-agent`; this skill owns the deal-collection workflow rather than duplicating the runtime manual.

## Standing product and delivery rules

Respect the current operator-defined channel exclusions in goals/GOAL_1/OPERATING_CONSTRAINTS.md. A template or old channel grant does not authorize use of an excluded platform.

New deal admission requires the live substantive CONTACTED gate, not a candidate list or a promising research result. Keep uncontacted exploration and negative/provisional findings in original private packages, discoverable through the economics knowledge entrypoint. A mixed round does not promote all its research into deals. Preserve legacy unsent, held, bounced and invalid attempts as nonqualified audit/reconciliation cases; supported repair must retain original effects and attempt consumption. Knowledge organization grants no operational migration or remediation authority.

## One-shot buyer-reply workflow

1. Open the live Desk inventory read-only and enumerate verified contacted threads by native ID, account and expected actor/anchor. Keep unsent, held, hard-bounced and contact-recovery-only entries separate; they are not ordinary buyer reply threads.
2. With current read authority, check those exact threads at source through the [one-shot read recipe](references/monitor-lifecycle-and-health.md#one-shot-buyer-reply-check). Do not run or rearm the watcher, send follow-ups, or write mailbox flags, cursors or shared Desk state as part of a status-only check. Save each channel's result separately as it completes so a later connector error cannot erase usable evidence.
3. Lead with whether a buyer reply was observed, the check time and coverage. Distinguish buyer replies from delivery notices, auto-replies and public contact corrections; report failed or partial sources as unknown, not silent. No match is not proof of delivery or reading. When another task follows the quick check, report this result first rather than withholding it until that task finishes.

### 2.1 Concrete execution pattern (Gmail via Hermes EmailAdapter)


**Pitfall**: Do not treat a clean reply check (0 observations) as proof of delivery or absence of bounce. It is a bounded observation at a point in time. Report coverage explicitly and preserve unknown transmission outcomes.

**Pitfall**: Do not include unsent, held, hard-bounced, or contact-recovery-only entries in the ordinary buyer reply thread list. They have different lifecycle semantics and will produce false "no reply" results.

## Storage and continuation workflow

1. Establish acceptance as actual job continuation from Deal Desk, not merely survival of files after chat deletion. Inventory the central database against every current commercial ledger and work checkpoint; discover later rounds rather than hardcoding a final round. Compute distinct contacted exchanges separately from unsent, held, hard-bounced and contact-recovery-only records.
2. Inspect original intents, consumed attempts, exact-channel readbacks, authority/stop records, offer/materials and next actions. Parse and hash original bytes, not rendered or truncated tool text. Label stored receipt checks separately from fresh inbox observations; resolve newer factual evidence versus stale checkpoints without silently closing tasks or renewing authority.
3. Consolidate a source-grounded continuation dossier for every inventory entry, including blocked/held entries. Put the exact verified correspondence and next decision in the ordinary resume view; make bulk supporting evidence available on demand. Retain selected original content inside Deal Desk, because a path and hash cannot recover missing bytes. Follow [self-contained deal continuity](references/deal-continuity.md) for fields, import and recovery checks.
4. Install only through the reviewed supported dossier/import path, transactionally with a consistent backup, immutable revisions and idempotent repeat import. Never insert or repair opportunity, thread or dossier rows with ad-hoc SQL or direct table writes: those bypass packet validation and can leave misleading stage labels or missing dossiers. Preserve existing thread identity/enrollment/cursors, queued actions, observations and terminal controls; create new records explicitly inactive. Immediately run `check-dossiers`, verify the expected new IDs/revisions and stage bindings, and read back each installed dossier. A Sent artifact or successful row insert alone is not a valid dossier or proof that the contact met its qualification gate. Verify actual data coverage/readback separately from passing implementation tests or delegates preparing staging files.
5. Exercise fresh-process recovery from a candidate copy with source-file/chat/network access denied, then inspect whether the dossier supports the concrete next job decision. After an authorized import, read back the actual Deal Desk and compare dossier hashes and preserved state against the verified candidate and baseline. Candidate recovery proves neither live installation nor current authorization; report each gate separately.
6. If deletion is also requested, inspect the installed delete path/hooks and notification origins: hard deletion can remove lineage/delegate history, dumps and unreferenced media. Archive is an option for sidebar cleanup, not a substitute for making Deal Desk resumable. Before irreversible deletion, verify the needed private export and independent backup/restore; do not claim lossless readiness from file existence.

### 1.1 Inventory reconciliation: central SQLite vs generated README/view

The central `pipeline.sqlite3` is the authoritative store. The generated `README.md` and `deals/*.md` views are **stale by design** — they are rebuilt on demand, not automatically synchronized.


**Procedure**:
1. Run `python -m tools.deal_desk.cli check-dossiers` — validates central DB integrity and dossier coverage
2. Compare SQLite count (via `check-dossiers` output) with README count
3. If README is stale, note the discrepancy in the round checkpoint; do not regenerate views unless explicitly authorized
4. The central DB is the source of truth for dedupe, inventory, and continuation

**Pitfall**: Do not treat the README/view count as the actual Deal Desk inventory. It is a cached view that lags behind the central DB. Always verify with `check-dossiers` or direct SQLite query before making dedupe or counting decisions.

## Procedure

### 1. Establish the deliverable and current authority

Read the latest request, current work record, source contract and live lifecycle before editing. Define acceptance separately for source repair, installed behavior and any requested active-run proof. Resolve the approved profile, deployment, owned job, stop/expiry/budgets and permitted read/send scope; an alert's suggested run/resume command is not authorization.

Partition delegated work by files and acceptance checks. Pass the current task, authority, forbidden actions and evidence requirements explicitly. Respect the designated live-state owner; under a parent-only grant, keep reviewers on source and synthetic fixtures rather than expanding their access for convenience.

### 2. Capture a bounded, read-only baseline

Reconcile native occurrences, admitted application polls, committed observations, model admissions and outbound attempts as different counters. Inspect per-thread latest attempts, latest complete reads, coverage and source timestamps—not just scheduler state or an empty queue. Verify that inspection helpers are actually read-only before calling them.

Separate observed historical evidence, a present diagnostic read and unresolved causes. Do not rerun a terminal job to investigate it. If authorized, use a bounded exact-source READ probe with no model/send/pipeline/cursor commits; current connectivity cannot uniquely explain an older discarded exception.

### 3. Reproduce the consumer-visible failure

Write RED tests at the boundary that failed: cold worker imports, launcher/native exit handling, signal suppression, normalized collection and store/queue integration. Include production-shaped fixtures, not only isolated adapter mocks. Inspect the monitor's stdout/hash/model-admission contract before changing terminal output.

Use the focused matrices and command recipes in [monitor lifecycle and health](references/monitor-lifecycle-and-health.md).

### 4. Implement the smallest reusable repair

Preserve existing stores, queues and native structures. Register trusted adapters explicitly; do not load code from platform names, database rows or model text. Normalize exactly attributable results, isolate failed/unsupported channels, and prevent incomplete reads from advancing cursors. Read capability must not select an outbound transport.

Keep diagnostics fixed and sanitized. Make partial/failure/recovery transitions distinguishable without poll-time noise; keep model and send caps enforced. Bound worker I/O and wall time. Preserve real nullability and other legitimate source differences rather than forcing every platform into email or public-URL assumptions.

List throughput, whole-pass, pending-event and payload limits. A finite batch test is not proof of durable fairness after repeated timeouts or infinite scalability; add persistent scheduling/backpressure only for an evidenced workload need.

### 5. Verify integration and final dependency identity

Run targeted RED→GREEN cases, the full relevant integration pattern and independent adversarial checks. Test more than one batch and a third synthetic source, plus malformed/foreign/duplicate attribution and failure isolation. Reject changes to every decision-critical transitive source dependency before collection.

Use strict ResourceWarning checks and close fixture connections explicitly. Record commands/discovery patterns with counts; do not combine overlapping reviewer totals. Preserve initial review failures and rerun after their fixes. Match the final reviewed hashes, not merely version labels or an earlier passing tree.

### 6. Install within scope and read back the effect

Before an authorized installation, recheck the exact lifecycle and preserve the existing wrapper bytes plus control/grant/manifest/pipeline evidence. Install only the reviewed artifact, compare the actual installed hash, and exercise the safe installed entrypoint. Verify resulting output and unchanged terminal state/counters rather than treating a successful write as completion.

Label direct terminal invocation, synthetic scheduler tests and a genuine native timer separately. Never substitute manual execution for autonomous timer proof or replenish a terminal run to fill a missed acceptance gate. If an effect is uncertain, reconcile the exact target before retrying.

### 7. Close the repair without overstating operation

Update the versioned work record and runbook using the runtime's required contract grammar and list-update semantics; keep historical evidence distinct from current blockers. Save accepted criteria, exact verification artifacts, rollback bytes, active/inactive status and remaining scope/availability/scale limits. Close only verified work.

Summarize the result in this order: what was changed and installed; what execution proved; whether monitoring is currently active; remaining platform/coverage limits and any fresh activation decision. A synthetic platform test proves the extension interface, not real platform integration, buyer assent or revenue.
