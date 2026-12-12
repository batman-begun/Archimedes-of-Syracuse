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


Open decisions for the next design/implementation gate: first review-window duration and own-time floor size; initial model/provider and cost ceiling; plugin release and exact Desktop/gateway behavior; read-only source/tool allowlist; livelihood accounting window and treatment of runtime/founder labor; first reversible value test; always-on runtime needs; observatory and approval UX. Repository remains private and no license decision is changed by this PR. Economic feasibility is unproven; no claim of model subjective experience.

## Naming and repository

The founder approved **Archimedes of Syracuse** and requested this private repository on 2026-11-28. `ARCHIMEDES` remains the historical project ID used to resolve the archived records. The private visibility choice applies to the GitHub repository. License remains open.

The earlier acceptance of USD 200/month as an illustrative threshold and the fixed 20/30/50 sequence are historical placeholders superseded by DEC-002 and DEC-003. This PR adds no live commercial, profile, plugin, credential or background-runtime authorization.

## Clean distribution preparation — 2026-12-10

- DEC-013: The owner requested implementation of the clean distribution described in the consolidation discussion: retain reusable goals/tasks/jobs/tools/harness/skills/memory mechanisms and their Hermes dependency; exclude instance task/job data, sessions, logs, credentials and grants. Local packaging and offline checks are authorized. This does not activate or alter the running instance.
- DEC-014: Repository visibility is public, matching the existing GitHub repository and the owner's explicit confirmation. This supersedes the earlier private-repository metadata for the public distribution; private audit and instance evidence remain outside Git.
- DEC-015: The owner selected **Apache-2.0** for Archimedes-owned code. Existing third-party and skill notices retain their original scope; Hermes is MIT and HeartBeat is Apache-2.0.
- DEC-016: The release candidate is a clean template/mechanism distribution. Fresh-device viability, model startup, connector execution, cross-OS behavior and non-Hermes runtime equivalence remain NOT_RUN. Preparing this candidate is not a GitHub push, merge or live release grant.

Prior entries remain the record of their original dates/scopes. The new templates do not modify live goal authority or import historical grants.

## GitHub source update — 2026-12-10

- DEC-017: After local candidate preparation, the founder requested that the repository update proceed using the preparation thread as context. Publish the prepared clean source candidate through a GitHub PR and check remote CI before integration. This extends DEC-016's local-only preparation scope to the source repository update; clean-device/runtime testing, operational capability grants and tagged releases remain separate decisions.

## Architecture audit and local source checkpoint — 2026-12-11

- DEC-018: The founder requested a full Archimedes audit against the latest accessible system and authorized a local repository commit if meaningful reusable differences were found. The selected delta is economic knowledge organization/retrieval, research evidence consolidation and bounded recovery procedures, with empty receiving-instance knowledge templates. Record source hashes and packaging adaptations; exclude accumulated private research, instance state and permissions. This authorizes the reviewed local source checkpoint, not a live update, model/connector/scheduler action, push, merge or tagged release. Existing decisions and completed grants remain historical within their original scope.

- DEC-019: After receiving the audit conclusion and local source checkpoint `7e3a81c`, the founder requested publication of the meaningful changes to the repository. Push the prepared audit/procedure branch and open its GitHub PR, preserving the stated evidence limits and public-safe payload. This extends DEC-018 to source publication; runtime activation, merge and tagged release remain separate scopes.

## Architectural independence: preservation pilot — 2026-12-12

- DEC-020: The founder requested that Archimedes become an independent architecture, proposed **Architectural Distillation & Independence**, and then explicitly commissioned its first source/build preservation and restore step. This authorizes local artifact/tooling work, public build-input acquisition and scratch offline reconstruction of the exact dependency pins. The implemented pilot targets macOS arm64 base Python dependencies; its [receipt and limits](PRESERVATION.md) distinguish retained source/build inputs from full host operation, clean-device boot and architectural independence. No live profile/model/connector/scheduler activation, state migration, source extraction, commit/push or release follows from this preservation grant. Earlier decisions retain their original scope/history.

- DEC-021: Following the founder's commit follow-up, preserve the completed P0 tools/tests/provenance and independence/recovery documentation as a local source checkpoint. The dependency archive and private receipts remain outside Git; unrelated untracked duplicates are excluded by explicit path selection. This extends the preceding local-work checkpoint to a Git commit only; push, merge, release, off-device artifact publication and runtime activation remain separate scopes.

- DEC-022: The founder clarified that P0 should be committed to their GitHub account. Publish `build/preservation-p0` and open its source PR to `main`, with fresh remote CI. This extends DEC-021 to GitHub source publication. The dependency archive and private evidence remain outside the repository; merge, tagged release, artifact redistribution and live runtime changes are not part of this source update.
