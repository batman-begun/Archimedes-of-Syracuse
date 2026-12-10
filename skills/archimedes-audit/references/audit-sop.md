# Architecture, maturity and portability SOP

## 1. Establish the evidence boundary

Start with project intent and current founder scope, not product marketing. Identify the latest authoritative closeout and amendments; retain older decisions as history. Do not make an old bootstrap proposal into current runtime policy. An active scheduler row is not proof of permission; a STOPPED pilot is not proof every other lane is stopped.

Discover incrementally from the workspace and documented roots. Expand to app support, wrappers, plugins, memory stores, source checkouts and archives when a reference or missing dependency warrants it. Avoid exhaustive home-directory dumps. Record pruned trees, OS access errors, missing roots and inaccessible devices. The result is a scoped audit, not exhaustive disk forensics.

For each root, record role, owner, real path/link target, branch/HEAD or artifact version, relevant dirty/untracked state, and whether the current runtime actually consumes it. Distinguish review repo, development checkout, runtime profile, installed host, distribution artifact, backups and historic experiments. Source-on-disk revision is not a loaded-process revision.

Use current manifests and sources to discover commands; do not invent CLI flags. Prefer existing fixtures and narrow verification tools after inspecting their effects. Record exact command, relevant non-secret environment, exit status, duration, source/test hashes and evidence path for checks you run. Avoid introducing new application tests for an audit alone. A different source revision or fixture set may make old and new pass counts incomparable.

## 2. Trace architecture and pressure points

| Area | Questions and evidence to follow |
|---|---|
| Intent and startup | Canonical goals/persona/policy; revisions and pins; default lookup vs overrides; context size/truncation; profile scoping; parent/child paths; unavailable-source handling; running module and cached session divergence |
| Memory and retrieval | Episodic/semantic/procedural/checkpoint stores; provenance, deduplication, contradiction and staleness; retrieval limits; compression loss; authority separation; export schema and migration |
| Skills/plugins/connectors | Discovery, selection and invocation contracts; generic host knowledge vs Archimedes-specific learning; dependency versions; side effects; hidden external files, subprocesses and services |
| Learning and evolution | Observation → candidate → evaluation → acceptance → promotion → rollback; who can change each layer; immutable source evidence; regression monitoring; whether model weights change or only external artifacts |
| Harness and effects | Provider/tool contracts, bounded retries, budgets, stop/revoke, permissions, audit; process/OS enforcement vs prompt requests; unknown effect outcomes, idempotency and retry duplication |
| Continuity | Checkpoint completeness/versioning; completed/pending/unknown work; approvals, budget and open decisions; interruption/concurrent writes; manual recovery and stale resume |
| Lifecycle and own-time | Scheduler DB vs specs/checkpoints, scoped lane IDs/status/fire counts; context isolation and resource bounds; ability to stay idle/stopped without restarting unrelated work |
| Packaging and operation | Install/update ownership; user-state preservation; rollback evidence; clean reconstruction from pinned source; private data boundaries; OS/runtime dependencies; diagnostic coverage |
| Enterprise use | One concrete workflow; identity/access boundaries, tenant/data isolation, secret provisioning, logs, supportability and license/redistribution constraints supported by evidence |

Trace representative paths end to end: entry surface → context construction → selected procedure/tool → effect boundary → receipt/checkpoint. A diagram should distinguish data flow and authority where that matters. Evaluate only the features the workflow needs; do not demand every enterprise feature as a universal blocker.

Look for plausible failures with concrete triggers: moved source paths, malformed index, identity mismatch, missing plugin/provider, stale prompt, concurrent learning updates, partial checkpoint/install, unknown tool outcome, inherited absolute paths, unsupported OS utilities, or a dependency unavailable on the target. Use source reasoning or scratch fixtures; do not provoke live failures. Distinguish reproducible defects, design risks, evidence gaps, and optional improvements.

Each finding has an ID, type, severity, affected scope, trigger, impact, evidence/confidence, proposed bounded fix and acceptance check. Set severity from the effect on the target workflow: critical for demonstrated severe unauthorized effects/data exposure; high for core correctness/control/portability failure; medium for material reliability or operability risk; low for maintenance friction. Missing evidence alone is not a proven critical vulnerability. Prioritize by impact, likelihood and dependency order; no need to fill every severity band.

## 3. Evaluate maturity and actual usefulness

Rate each dimension separately: intent delivery; memory/retrieval; skills/tool integration; learning/promotion; continuity/recovery; lifecycle/control; observability/provenance; packaging/operations; and measured workflow efficacy.

| Level | Required evidence within the stated scope |
|---|---|
| M0 — specified | Design exists; implementation not demonstrated |
| M1 — implemented | Inspectable code/artifacts implement the mechanism |
| M2 — locally verified | Relevant deterministic/integration checks pass with reproducible evidence |
| M3 — runtime demonstrated | Bounded actual runtime path is evidenced, with outcomes and limits |
| M4 — operationally validated | Repeated representative workflow and failure/recovery results under defined controls |
| UNKNOWN | Evidence missing/inaccessible; do not assign zero or infer a level |

Mark each rating's evidence freshness, confidence and scope. A mechanism can be M2 while efficacy remains UNKNOWN. A documentation-only stub cannot borrow the host platform's maturity. Use narrower claims if the evidence falls between levels; no average score or arbitrary “80% complete.” Summarize which capabilities are usable now, which need an operator and which are only proposed.

For learning, distinguish changes to memory, procedures, harness/config and weights. Describe who discovered the issue, selected the change, implemented it, evaluated it and approved promotion. One externally assigned engineering repair is evidence of that bounded engineering loop, not proof of autonomous self-evolution.

Review/mutation/reuse counts show activity. To claim improved results, require a matched baseline, held-out tasks, predeclared criteria, comparable model/tools/budget, accepted completion/correctness, intervention/error rate and total observed usage/cost. Include learning/review/retrieval/maintenance overhead. Unknown pricing remains unknown. Keep negative results, closed experiments and failure receipts; do not reopen them from the audit.

## 4. Assess “copy the whole package” precisely

First define the product unit:

- **Clean starter:** identity/goal templates, procedures, code and configuration schemas sufficient for a new installation; no accumulated private history.
- **Working-agent migration:** approved identity, learned skills/memory, task/checkpoint state, provenance, schema versions and explicit treatment of pending work and grants.

For each, inventory what is INCLUDED, EXCLUDED, REQUIRES_PROVISIONING, or UNKNOWN. Examine goal/persona, memory, learned procedures, harness/plugins, model/provider configuration, tools/connectors, checkpoint/work store, lifecycle configuration and observability. Do not describe a small orientation starter as the entire working brain. Review metadata/schema/sample fixtures instead of copying sensitive contents. Credentials, browser sessions and machine identity must be reprovisioned; old schedules, approvals or pending effects must not silently activate on a destination.

Build two separate matrices:

1. **Component coupling:** capability → Archimedes-owned data/logic → host/vendor dependency → portable schema/API or required adapter → migration work → potential capability loss → proof needed.
2. **Destination readiness:** destination/device/OS/CPU/runtime/version → artifact and prerequisites → actual evidence → blockers/unknowns → smallest acceptance test.

Assess these destinations even when evidence is absent:

| Destination | Evidence required to claim verified |
|---|---|
| Another isolated root on this host | Same artifact; blocked reads from original profile/workspace; default resolution and relevant preservation checks |
| Clean device, same OS | Actual clean-device install, provisioned dependencies, no original paths/caches/registry; startup and chosen workflow checks |
| Another OS/CPU | Actual target execution; compatible paths, symlinks/permissions, shell utilities, native libraries, case sensitivity and services; workflow/recovery checks |
| Another agent runtime without Hermes | Replacement adapter/harness actually runs context, memory, skills/tools, continuity and stop semantics without Hermes imports, process, install registry or services |

Use PASS/FAIL/NOT_RUN/BLOCKED per destination and action. A container or second root is not a second physical device; name its actual isolation. Portability stages are independent: a Linux adapter can exist while clean macOS deployment is untested. A platform-independent file format is useful but not proof of equivalent behavior on another host.

For **Nous Hermes independence**, identify concrete imports, plugin callbacks, home/profile resolution, session/context lifecycle, provider/tool/MCP dispatch, memory/review/mutation stores, child handoff, scheduler, distribution/update and gateway assumptions. Classify each dependency as DATA_PORTABLE, ADAPTER_REQUIRED, HARNESS_REPLACEMENT_REQUIRED, or UNKNOWN and justify it.

Propose the smallest vendor-neutral seam supported by the observed design: versioned intent/data, memory/retrieval, tool/effect results, checkpoints/approval state, bounded session controls and an external observability contract. Separate the model/provider choice from the agent-runtime choice: OpenAI-compatible model endpoints alone do not remove Hermes coupling. An alternate runtime that secretly shells out to Hermes is still dependent. Preserve capability semantics and record losses; translating prompts alone cannot establish equivalence.

For a future validation plan, specify an exact versioned artifact, source checkpoint including currently uncommitted implementation, manifest/inventory/checksums, prerequisites, secret provisioning, compatibility and license assumptions, install/verify/update/rollback/user-data preservation, and default-inert lifecycle. Check stale live writes and snapshot consistency for migration. A lockfile/hash is not an immutable independent trust root. Assess “one click” only for the tested installation scope; organization consent and credential onboarding remain explicit prerequisites.

Audit these contracts without performing installation, migration or runtime probes unless the user has authorized those exact actions. Missing target access is NOT_RUN/BLOCKED, not a reason to stop the accessible local review.

## 5. Report and compare

Write a report organized around conclusions, with enough citations to reproduce or challenge them:

1. **Verdict and baseline:** current usability, maturity limits, starter vs working-agent portability, Hermes independence, timestamp, roots, revisions/dirty state and authority boundary.
2. **Current architecture:** main components, data/control flows, observed configuration vs loaded/runtime evidence, host-provided vs Archimedes-owned layers.
3. **Findings:** prioritized issue register including latent failures and uncertainty; no unsupported vulnerability claims.
4. **Maturity and learning:** dimensions, scope/confidence/evidence, actual task results or their absence, promotion/control limits.
5. **Portability:** payload coverage, coupling and destination matrices; concrete migration/adapter proposal with capability-loss and licensing unknowns.
6. **Delta:** previous finding IDs → FIXED / PARTIAL / OPEN / REGRESSED / UNVERIFIED; support FIXED with fresh checks of the relevant path. Identify new findings and changed conclusions. Do not compare unrelated test suites as growth in capability. If no baseline exists, say so and establish one.
7. **Verification ledger:** claim/check, evidence tag, PASS/FAIL/NOT_RUN/BLOCKED, command/method, artifact/revision, timestamp and limits. Keep historical receipts clearly historical; record coverage and non-atomic multi-store snapshots.
8. **Next step:** one highest-value bounded action, target workflow, acceptance criteria, expected resource/cost assumptions and relevant existing grant or exact missing authorization. Additional recommendations can be ordered behind it. Do not imply the proposal was executed.

Keep detailed inventories/logs private; source links in the sanitized report must not expose secrets or private conversations. Append a short STATE entry linking the report, private evidence location, fresh verification summary, excluded actions and next step. Existing R1/R2/goal completion and stopped/closed status stay scoped to their original records unless newer attributable evidence changes them.

## Local historical anchors — discover, do not hardcode as current truth

In the original review repo, docs 07 and 10 are the initial device audit and independent post-R1 review; docs 08 and 09 are the bounded repair brief and closeout. STATE links implementation, current profile and private artifacts. Start there when available. On a new device/runtime use the new project entry records; do not assume a source-device home directory, Hermes version 0.23.5, any particular test count, an active schedule, or continued validity of an old grant.

These files are supporting provenance, not dependencies of the skill. If T3 history is unavailable, use sanitized reports and current artifacts. If the reference files are missing, continue with accessible evidence and label the baseline gap.
