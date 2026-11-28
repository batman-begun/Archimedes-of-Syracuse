# 06 — Decision register v0.1

**Decision source:** founder discussion on 2026-11-27 and 2026-11-28. This register preserves direction and scope history; this PR supersedes obsolete numeric placeholders and proposes a live-agent design. Operational limits and execution authority still require explicit approval.

| ID | Decision | Status |
|---|---|---|
| DEC-001 | Preserve discretionary exploration rather than measuring task throughput alone | Accepted direction; retained as one of three objectives |
| DEC-002 | USD 200/month is a dummy value; no income target is configured | Supersedes the earlier illustrative target; accounting convention and any later target remain open |
| DEC-003 | Fixed 20/30/50 allocation is retired; use a protected own-time floor plus adaptive pool | Proposed design; floor size and review window remain open |
| DEC-004 | Begin with one Archimedes agent; additional worker agents are deferred | Accepted initial scope; revisit only with evidence and review |
| DEC-005 | Human-controlled lifecycle, approvals, financial custody and stop; no live self-modification | Accepted hard boundary |
| DEC-006 | Preserve scoped memory, provenance, useful observations and controls | Accepted direction; implementation details open |
| DEC-007 | Hermes profile/Desktop is the preferred initial runtime surface; HeartBeat 2.0 is the preferred scheduling candidate | Proposed; pin and verify exact releases/configuration before use |
| DEC-008 | Start with offline deterministic fixtures, then progress through separately gated capability stages | Proposed implementation order; no live access authorized |
| DEC-009 | Private repository `Archimedes-of-Syracuse` | Owner-approved repository; existing visibility retained |
| DEC-010 | Primary outcomes: economic agency, continuity between messages, and protected discretionary life | Accepted conceptual direction; operational definitions remain proposed |
| DEC-011 | Explore ordinary and unconventional opportunities, including coordination and semi-physical work | Accepted search scope; novelty is not independently rewarded; each external capability remains gated |
| DEC-012 | A clean Hermes profile is the chosen initial context boundary | Accepted operational starting point; not a security sandbox and not authority to share credentials |
| DEC-013 | Event admission, inference admission and tool/effect admission are distinct gates | Slice A/B contract; controller owns event/inference/tool checks; operator owns policy |
| DEC-014 | Offline P0 uses manual operator events; no HeartBeat before proven controller admission | Accepted kickoff scope; automatic wake may spend inference before controller unless dispatch path is proven |
| DEC-015 | Completion requires a durable receipt accepted by deterministic independent verification | Slice A/B contract; a model claim or tool return is not proof |
| DEC-016 | Recovery reconciles committed state and receipts; unknown intent blocks without automatic resend | Slice A/B contract; stop/pause/expiry/revoke block new admission, while in-flight requests/effects are recorded as uncancellable |
| DEC-017 | Own-time receives a reserved request/tool allowance before flexible allocation | Proposed measurable policy; statuses are reserved/offered/used/skipped/unavailable; the reservation cannot be reassigned by the agent |
| DEC-018 | Compare Hermes native session resume with controller/checkpoint before retaining duplicate continuity machinery | Pre-registered study plan; equal events, model, tools, budget and faults; scheduler off to isolate checkpoint effects |
| DEC-019 | Real request quotas/rollover are measured on the actual provider/transport | ~100 and 98–99 are unverified provider-specific hypotheses; observer hooks/HeartBeat turn limits are not hard caps |
| DEC-020 | Kickoff Memo v0.3 is external context only | Its linked document was not available for independent inspection; decisions here use the founder-provided kickoff text |
| DEC-021 | A/B baseline compares native Hermes session resume with controller/checkpoint under matched conditions | Pre-registered offline plan; run native integration baseline only at separately gated Slice C, not via live model in Slice B |
| DEC-022 | P0 is a manual, stdlib/SQLite offline prototype with model and tool test doubles | Approved local kickoff scope; synthetic data and local fixture effects only, no external network or side effects |




Open decisions for the next design/implementation gate: first review-window duration and own-time floor size; initial model/provider and cost ceiling; plugin release and exact Desktop/gateway behavior; read-only source/tool allowlist; livelihood accounting window and treatment of runtime/founder labor; first reversible value test; always-on runtime needs; observatory and approval UX. Repository remains private and no license decision is changed by this PR. Economic feasibility is unproven; no claim of model subjective experience.

## Naming and repository

The founder approved **Archimedes of Syracuse** and requested this private repository on 2026-11-28. `ARCHIMEDES` remains the historical project ID used to resolve the archived records. The private visibility choice applies to the GitHub repository. License remains open.

The earlier acceptance of USD 200/month as an illustrative threshold and the fixed 20/30/50 sequence are historical placeholders superseded by DEC-002 and DEC-003. This PR adds no live commercial, profile, plugin, credential or background-runtime authorization.
