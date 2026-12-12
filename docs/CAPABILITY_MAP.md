# Distribution architecture and source coverage

The repository supplies the Archimedes-owned layer plus pinned external source dependencies. The clean profile initializes records on demand; it does not reproduce an accumulated working agent or claim all implemented controls sit on every runtime path.

| Capability | Repository-owned implementation | Pinned host/dependency implementation | Present limitation |
|---|---|---|---|
| Identity and goals | `profiles/archimedes/SOUL.md`, goal templates/INDEX, `integrations/hermes-goal-context` | Hermes `agent/system_prompt.py`, `hermes_cli/plugins_context.py`, `hermes_constants.py` | Registered callbacks/export are locally verified; fresh receiving-runtime prompt/child delivery is NOT_RUN |
| Projects/subgoals/tasks | `profiles/archimedes/goals/bin/goal_work.py`, WORKFLOW/HANDOFF and templates | Hermes persistent goals/Kanban/child APIs are host facilities | Version lock/atomic record graph checks are local file controls, not worker leases or effect authorization |
| Bounded controller | `archimedes/controller.py`, model/tool/verifier and CLI | An actual host/provider/effect adapter still has to be commissioned | Offline SQLite controller is not universally installed before Hermes inference/effects |
| Jobs and triggers | `tools/deal_desk/runtime.py`, scheduled/canary/production/launcher and health mechanisms | Hermes `cron/jobs.py` and cron execution; HeartBeat `heartbeat2/` at its locked commit | No task/job/grant is supplied; disabled HeartBeat inherits ordinary conversation permissions when later enabled |
| Deal storage and continuation | Deal Desk store/continuation/importer/dispatcher/channels/monitor/followup | Connector transports use Hermes gateway/email APIs; public Colony READ adapter is provided | New dossier imports remain inactive; legacy-ledger imports require explicit monitoring enrollment; external effects require current grants and provisioned identities |
| Memory and retrieval | Awareness learning-history contract; behavioral-memory heuristic store/evaluator/rollback | Hermes `tools/memory_tool.py`, `tools/memory_tool_store.py`, `agent/memory_provider.py`, `agent/memory_manager.py`, session search/context compression | No memory entries or histories are shipped; quality improvement and checkpoint-only recovery are unproven |
| Learning and skills | Custom skill payload and memory experiments; `packaging/SKILLS.json` inventories all 54 selected skills | Hermes `agent/background_review.py`, `agent/curator.py`, `tools/skill_manager_tool.py`, `tools/skill_ledger.py`, `tools/write_approval.py` | Background review/curator disabled initially; mutation activity does not establish gain or alter model weights |
| Tool discovery/effects | Deal Desk adapter seam and outcome receipts; profile procedures | Hermes tool registry/dispatch, MCP, provider routing, plugins and platform adapters | Credentials, OS programs, connector consent, tool-specific dependencies and host sandbox configuration must be provisioned |
| Metering/provenance | `integrations/archimedes-resource-meter`, package/source/dependency hashes | Hermes request/auxiliary hook payloads and provider accounting | Observed metadata only; no invoice, universal request counter or hard dollar cap |
| Protected own time | Goal 3 and `owned-time/CONTEXT_POLICY.md` | A chosen host surface must implement separate context/resource admission | Ordinary work context cannot simply be relabeled; isolated receiving-runtime lane is NOT_RUN |
| Install/update/rollback | `bootstrap.py`, allowlisted manifest, receipt, collision/hash checks and rollback | Pinned dependency source fetch plus host's dependency lock | Same-host scratch checks only; no live/native Hermes install or clean-device viability claim |

Hermes is obtained at `a428f5344f777ccafe389c79d5b09384abef1437` (0.23.5); HeartBeat at `0203250ece2a9c6e0ce0a7cbd5a4448f29800a49` (0.5.3). Their source, lockfiles and implementation are downloadable through bootstrap, keeping upstream architecture/behavior available without silently forking it. `dependencies.lock.json` pins license/manifest/lock bytes where present. The host uses its own dependency lock; optional tool dependencies remain in its extra/onboarding contracts.

The profile's 16 custom skill trees are materialized from regular-file snapshots, with case history and device references removed. The 38 matching Hermes skill trees are copied from exact locked Git objects during complete installation. Existing MIT/Batcave/Hallmark notices are preserved. Other optional Hermes platform plugins remain available through their own upstream catalog/onboarding, with no account or live configuration copied.

## Replacement runtime seam

Goal Markdown/INDEX, task/dossier schemas and selected procedural skills are data-portable. Context assembly, profile resolution, provider/tool/MCP dispatch, session/child lifecycle, retrieval/learning services, scheduling, host effect controls and secret provisioning need adapters or replacement harnesses. Replacing a model endpoint alone does not remove Hermes dependency.

A future adapter must preserve versioned intent, bounded context, scoped memory/retrieval, tool/effect outcome receipts, current approval/budget/stop state, checkpoint uncertainty and external observability. No alternate runtime is selected or implemented by this distribution. Cross-device/OS/runtime validation is separate from repository completeness.

## Upstream-loss recovery pilot — 2026-12-12

The [P0 preservation pilot](PRESERVATION.md) now retains both exact source trees, target Python/uv archives and the base Python wheel closure in a portable owner-local archive. Archive-only restoration/build passes with network and original source/cache reads denied; the existing bootstrap accepts the restored dependency checkouts. This establishes local recovery of the declared inputs when source origins are unavailable. Full host/UI/optional-tool operation, off-device durability, clean-device boot and replacement of Hermes as the runtime remain unverified.

## Procedure and knowledge delta — 2026-12-11

The [current audit](audits/2026-12-11_215058_ARCHIMEDES_AUDIT.md) compares the working profile and integration source with the packaged `a6532d5` baseline. Controller, versioned work-store, goal-context plugin, behavioral-memory implementation and meter logic remain the same in the compared paths. Many byte differences are deliberate packaging adaptations already recorded by source provenance, not newer runtime features.

The selected new layer is procedural: economics skills retrieve source-linked learning before choosing search frames, keep uncontacted exploration outside new Deal Desk admission, distinguish education from acquisition, and recover the latest checkpoint without reviving old authority. Research procedures independently inspect child captures, remap citation IDs, preserve partial-read scope and separate hash/quote consistency from source validity and claim support. These rules do not add an enforced send gate, automatic retrieval or a learning-quality result.

The clean payload now includes `knowledge/economics/EXPLORATION_INDEX.json` and `EXPLORATION_LEARNING.md` as empty templates plus a generic economic-awareness reference. No working-instance research, buyer data, grants or schedules is imported. Their contents are package-owned; edited receiving-instance files remain protected by update's drift refusal. Working-agent migration still needs a separately reviewed state/export contract.
