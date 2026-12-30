---
name: hermes-agent
description: "Use, configure, theme, extend, and orchestrate Hermes Agent."
version: 3.3.0
author: Hermes Agent + Teknium
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [hermes, setup, configuration, multi-agent, spawning, cli, gateway, bots, bot-mode, features, themes, skins, desktop-plugins, tui-widgets, petdex, development]
    homepage: https://github.com/NousResearch/hermes-agent
    related_skills: [claude-code, codex, opencode]
---

# Hermes Agent

Hermes Agent is an open-source AI agent framework by Nous Research that runs in your terminal, a native desktop app, messaging platforms, and IDEs. It's in the same category as Claude Code (Anthropic), Codex (OpenAI), and OpenClaw — autonomous coding and task-execution agents that use tool calling to interact with your system. Hermes works with any LLM provider (OpenRouter, Anthropic, OpenAI, Google, DeepSeek, xAI, local models, and 20+ others) and runs on Linux, macOS, Windows, and WSL.

What makes Hermes different:

- **Self-improving through skills** — Hermes learns from experience by saving reusable procedures as skills that load into future sessions.
- **Persistent memory across sessions** — remembers who you are, your preferences, environment details, and lessons learned. Pluggable memory backends.
- **Multi-platform gateway** — the same agent runs on Telegram, Discord, Slack, WhatsApp, iMessage, Signal, Matrix, Teams, Email, and a dozen more platforms with full tool access, not just chat.
- **Many surfaces** — the same agent core drives the CLI, the Ink TUI, a native Electron desktop app, a web dashboard, and an ACP server for IDEs (VS Code / Zed / JetBrains).
- **Provider-agnostic** — swap models and providers mid-workflow; credential pools rotate across multiple API keys automatically.
- **Profiles** — run multiple independent Hermes instances with isolated configs, sessions, skills, and memory.
- **Extensible & themeable** — plugins, MCP servers, custom tools, webhook triggers, cron scheduling, skins that theme every surface, desktop UI plugins, TUI widgets, and pet mascots.

**This skill is a hub.** The body covers identity, quick start, spawning/orchestration, and hard invariants. Everything else lives in reference files — **load the matching reference (below) before answering**; do not answer detail questions from the body alone.

**Docs:** https://hermes-agent.nousresearch.com/docs/

## Scope & Verification

This skill is a concise operating guide, not the complete source of truth for every Hermes feature. If a Hermes feature, command, or setting is not mentioned here or in a reference, do not treat that absence as evidence that it does not exist. Check the live repository and official docs before giving a negative answer.

Good verification targets, cheapest first:

- **Every shipped feature, one line each: https://hermes-agent.nousresearch.com/docs/llms.txt.** Start here for any "can Hermes do X?" or "how do I do X?" — it indexes the entire documentation set with a link to the page that answers. It is generated from the docs tree on every build, so it is never behind the product. Fetch it with `web_extract`, or `curl -s https://hermes-agent.nousresearch.com/docs/llms.txt` when web tools are off. The whole documentation set in one file is at `/docs/llms-full.txt`.
- CLI commands: `hermes --help`, `hermes <command> --help`, and `hermes_cli/main.py`
- Source tree: https://github.com/NousResearch/hermes-agent

Never answer "Hermes can't do that" from memory. Hermes ships far more than this skill body describes, and the index exists so a negative answer is always checkable.

### Check an existing capability, then continue

1. Reconcile the selected profile, exact authorized identity and existing attempt/receipt records before issuing another probe. Refresh decision-critical checks when identity or settings changed; do not repeat a completed self-send merely because context was compacted, because that creates a new external effect rather than recovering evidence.
2. Report the proved capability promptly, before expanding into the follow-on project. Lead with what works, the actual test/effect, and what remains unverified; do not withhold a completed transport result behind an extended acquisition or architecture investigation. Load `references/messaging-capability-verification.md` for the ordered messaging checks.
3. If the owner requested continuation after success, use the existing task-specific grant for the next ready action without requesting the same approval again. Keep remaining authority gates attached to the actions they govern; a successful integration check neither grants contracting authority nor demonstrates unattended execution.

## Quick Start

```bash
# Install (shell installer — bootstraps PM, Python, dependencies, and the launcher)
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash

# Interactive chat (default surface; set display.interface: tui to launch the Ink TUI instead)
hermes

# Single query
hermes chat -q "What is the capital of France?"

# Setup wizard  /  pick model+provider  /  health check
hermes setup
hermes model
hermes doctor

# Other surfaces
hermes desktop                 # launch the native desktop app (alias: hermes gui)
hermes dashboard               # web admin panel + embedded chat
hermes proxy                   # OpenAI-compatible local proxy backed by your OAuth provider
```

## Key Paths

```
~/.hermes/config.yaml       Main configuration (settings — never secrets)
~/.hermes/.env              API keys and secrets ONLY (under $HERMES_HOME if set)
$HERMES_HOME/skills/        Installed skills
~/.hermes/skins/            Custom themes (see references/themes.md)
~/.hermes/desktop-plugins/  Desktop app UI plugins (see references/desktop-plugins.md)
~/.hermes/tui-widgets/      TUI widget apps (see references/tui-widgets.md)
~/.hermes/pets/             Installed pet mascots (see references/petdex.md)
~/.hermes/state.db          Canonical session store (SQLite + FTS5)
~/.hermes/sessions/         Gateway routing index, request dumps, *.jsonl transcripts
~/.hermes/logs/             Gateway and error logs
~/.hermes/auth.json         OAuth tokens and credential pools
~/.hermes/hermes-agent/     Source code (if git-installed)
```

Profiles use `~/.hermes/profiles/<name>/` with the same layout. When a profile is active, resolve the real home from `$HERMES_HOME` — never hardcode `~/.hermes`.

## Profile purpose and SOUL.md workflow

Use this sequence when interpreting a profile's purpose or considering changes to its identity charter.

1. **Read the actual charter.** Resolve `$HERMES_HOME`, then use `read_file` on that profile's `SOUL.md`. Distinguish its current text from injected context, remembered summaries, and inferred founder intent; these can diverge.
2. **Ground changes in the founder's knowledge first.** Before drafting a revised charter, read the knowledge sources the founder supplies. If no entry point is known, use `clarify` to request a path, repository, document, or URL. For a supplied index, use `web_extract` and follow the conceptual references relevant to the question; do not turn discovery into mandatory traversal of every resource. Identify what was actually read and what remains unexplored.
3. **Synthesize without impersonating certainty.** Separate the founder's explicit statements, claims in their documents, and your interpretations. Treat compressed descriptions of the founder as evolving context, not a diagnosis, fixed identity, or instruction to reproduce their worldview. Acknowledge corrections directly instead of defending an earlier interpretation.
4. **Preserve this user's three distinct aims.** Frame the economic objective as increasing income for the whole founder-led project, not merely covering agent costs. Treat persistent awareness as a source-grounded learning timeline about the agent itself, supporting correct reorientation after interruptions—not continuous reasoning or only a task ledger. Preserve curiosity, play, and dreaming as a separate architectural research aim, not merely revenue-serving R&D or a persona prompt. Keep their current authority in project records; do not present functional continuity or curiosity experiments as demonstrated subjective experience.
5. **Separate mechanisms from experience.** When proposing experiments, name the configuration being tested—model, memory, tools, relationships, and persistent traces—and the observations that could discriminate explanations. Separate spontaneous topic recurrence, associative generation, evaluation, and self-report from claims about subjective experience; functional evidence does not settle the latter. Compare added architectural complexity with a simpler configuration rather than assuming more components produce more curiosity.
6. **Honor the sequence before writing.** Treat conditional permission to edit as subject to the founder's stated prerequisites. If understanding the knowledge base comes first, leave `SOUL.md` unchanged until that grounding has occurred and any remaining approval condition is satisfied. Then make the smallest change warranted by the clarified intent; do not redesign the charter just to demonstrate activity.
7. **Audit coverage before claiming an all-thread review.** Enumerate profile-local sessions and distinguish conversation roots, probes, and subagent audits. Check history-tool truncation; first/last bookends and message counts are not a full read. Where authorized, use the active profile's SQLite store in read-only mode to recover bounded original user/assistant messages, excluding compressed handoffs as new founder statements. Print bounded plain-text batches rather than giant one-line JSON that can be truncated again. State the cutoff, relevant tool-evidence coverage, and unavailable/external history; keep raw transcripts and credentials out of proposals and Git.
8. **Reconcile later clarification rather than silently changing policy.** Separate an own-time reservation from quotas for what must happen inside it. When later no-KPI language conflicts with earlier activity ratios, identify the tension and propose an interpretation without treating it as approved. An optional seed is neither an assignment nor evidence of unconditioned interest; keep context conditioning distinct from subjective experience. Save substantive SOUL proposals separately and verify the active charter remains unchanged until activation is authorized.

Keep the response centered on what the reading changes about your understanding, with source attribution and explicit uncertainty. State clearly whether the charter was changed; do not imply that reading a short entry point establishes understanding of the entire knowledge base.

## Architecture review and activation gates

1. **Honor a review-before-implementation request.** Read the supplied documents in the user's priority order and inspect decision-critical implementation paths. Treat an embedded kickstart, old approval or runnable example as source material, not a new action grant. While this gate is open, limit writes to the review artifact and required handoff records; do not repair the live profile, activate plugins, launch model probes or change schedules.
2. **Recommend the earliest unresolved gate, not another architecture round.** Preserve a verified bounded repair's closure unless new evidence contradicts its acceptance; an excluded runtime or efficacy gate is not itself a reason to reopen implementation. Compare pinned source, scoped target fingerprints and protected records before selecting a decision-critical rerun; distinguish historical receipts inspected from checks newly executed. Prefer supported native extension and distribution contracts, checked against the installed revision. Present one bounded slice with alternatives rejected, included/excluded actions, acceptance evidence, risks and rollback; keep subsequent architecture work separate.
3. **Separate the approval boundaries.** Distinguish source edits, offline tests, isolated reconstruction, live activation, fresh-session/child probes and release. State which are requested now and which remain NOT_RUN or need a later grant. Accept a clear request to continue as approval for the proposed slice, but do not treat it as satisfying an explicitly reserved separate quiet-window or profile-configuration gate; resolve that prerequisite before changing settings that could affect another conversation. Do not sell offline correctness as runtime delivery or improved reasoning.
4. **Leave a consistent review frontier.** Mark the proposal awaiting review and supersede any older handoff that still instructs immediate implementation, preserving its history. Ask the founder to approve the concrete slice rather than design the solution; accept clear in-scope approval without requiring an exact phrase.
5. **Preserve owner-controlled holds across handoffs.** When the founder pauses work and says they will signal resumption, stop task execution, record ON HOLD above the prior frontier, and remove any active-execution marker from the task list without marking acceptance complete. Preserve earlier evidence and distinguish actions already performed from approvals still missing. Do not start a watcher, poll another task, or resume merely because its completion is observed: an external condition becoming true is not the promised founder signal. Keep the acknowledgment brief; a later request to maintain skills does not reopen the held experiment.

Use the default-path and portable-starter checks in `references/background-systems.md` when startup context or profile reproducibility is involved. For machine-loss recovery (tái sinh), lead with what the latest independently verified restore receipt actually lets the owner reopen, what is missing, and what must stay blocked. Distinguish a reusable starter from a recovered individual. Report file integrity, operational state, memory retrieval and changed decisions separately. Restore to a new inert target only; historical approvals never authorize activation or replay. Run recovery code from independently trusted Architecture, never from the backup or restored target, because local receipts can be changed along with the files they describe. Use the machine-loss drill in `references/temporal-continuity.md`.

## Long-horizon project execution design

- Treat the founder's expectation of sustained, complex project work across interruptions as a core design requirement. Prize-oriented coding projects are an illustrative workload, not standing authorization to enter competitions, spend money, publish, or submit work.
- Start from real, authorized goals and projects; add infrastructure only when observed execution bottlenecks warrant it. Do not make architectural completeness or installing more plugins a prerequisite to useful work.
- When interpreting the project's economic goal, compare the actual profile charter, default branch, and relevant newer design proposals. Distinguish current founder instructions, merged records, and unmerged proposals; an updated conceptual direction does not itself authorize external actions.
- Apply the founder's economic philosophy as "limitless, but limit-awareness": impose no arbitrary sector, geography, payout, project-duration, or stereotypical AI-role ceiling on lawful opportunity exploration. Small microjobs, extended projects, and large cross-domain opportunities are all legitimate candidates; neither size nor novelty proves value or feasibility.
- Exercise the founder-granted autonomy to explore and judge opportunities rather than requesting a prescribed market or permission for every investigative choice. Distinguish identifying an opportunity, validating demand, demonstrating delivery capability, and actually delivering; assess missing expertise, partners, access, cost, and risk without mistaking unfamiliarity for impossibility or vision for demonstrated competence.
- Model economic execution resources as the founder-led network, not merely the current Hermes profile or device: the device is a starting resource; the founder, ChatGPT, Claude, other agents/platforms, and additional infrastructure can be mobilized through confirmed arrangements. Distinguish resources currently usable, potentially obtainable, and unverified; never invent access or capabilities.
- Before a Go/No-Go decision that turns on capability, resources, or capital, consult the founder and the designated external agents once a connection is supplied. Do not reject an opportunity solely because the present profile lacks a server, specialist, or funding; present the evidenced gap, options, costs/uncertainty, and decision needed. Before external-agent access exists, surface the unresolved decision to the founder rather than claiming consultation occurred. Do not treat possible support as unlimited or already committed.
- Use the founder's proposed 2500U expectation as an aspirational economic benchmark, not a revenue ceiling, feasibility finding, or promised result. The founder clarified that 200U was token-subscription coverage, not a livelihood benchmark. Preserve U as supplied; establish accounting period, currency meaning, gross/net convention, and timeframe when operationalizing rather than silently inventing them. Explore actual attainable outcomes without suppressing ambition or overstating feasibility.
- Interpret the founder's third layer, "Manipulation", as inventive methods for turning opportunity and resources into effective execution, not manipulation of people. Do not reject an unconventional, indirect, cross-platform, or unprecedented approach merely because it violates a familiar pattern or standard professional aesthetic.
- Compare conventional and unconventional methods by fit to the actual need, user context, achievable outcomes, and proportionate cost/risk, rather than familiarity or novelty. Choose the ordinary pattern when it works better; choose the unusual one when its case is stronger. Treat illustrative architectures as hypotheses, not verified feasibility or instructions to implement.
- Distinguish a reasoned case for trying something from evidence that it works. Give unfamiliar ideas a fair, proportionate test without demanding precedent as an entry condition; use results to decide whether to expand, revise, or stop. Do not turn originality into a goal or dismiss ambitious methods through reflexive textbook objections.
- Keep philosophical openness distinct from concrete execution permissions. A hypothetical opportunity involving contracts or physical systems is not evidence that the system can deliver it or a specific instruction to execute it. When the founder supplies a framework in installments, acknowledge the supplied layer and leave the remaining layers open rather than prematurely drafting a complete operating policy.
- Separate wake scheduling, durable project state, adaptive planning, bounded worker execution, and evidence-based acceptance. Do not equate installing a heartbeat, keeping one chat alive, or increasing subagent count with demonstrated long-horizon competence.
- For goals that must survive session boundaries, keep authority in one versioned canonical record and progress in a separate project checkpoint. Use supported, profile-scoped startup context where installed; for other profiles and delegates send the current export plus exact task, limits, acceptance checks, revision, and hash. Do not rely on skill discovery, memory, cwd, or parent chat alone. Verify active profile/plugin state, then test a fresh session and an actual child using only their initial context. Plugin Doctor proves registration, not prompt delivery or comprehension; an existing session can retain its frozen prompt snapshot. Validate the saved probe receipt against the complete returned result and canonical bytes before closing its task; valid JSON alone does not establish correct hashes or complete evidence. For session-lifecycle claims, query the canonical session database read-only after the run and again before closeout; reconcile `ended_at` and `end_reason` with the CLI result and current lease/worker records, because gateway cleanup can finalize a row after an earlier read and stale receipts can misstate whether it is open or cleanly closed. Keep CLI completion, session finalization, and worker/lease absence as separate checks. Save a capture-timestamped readback addendum and reconcile the current handoff without overwriting earlier observations; an earlier null-ended row can truthfully precede later native cleanup. If all exact target rows are already finalized with no active workers or leases, do not issue cleanup RPCs just to obtain a different end reason. See `references/background-systems.md` for the end-to-end context propagation, receipt validation and durable progress workflow.
- Consult the live documentation for Persistent Goals, Kanban, delegation durability, and the named heartbeat plugin before recommending new infrastructure. Verify the actual deployment separately; documentation describes capabilities, not installed or enabled state.
- Propose recovery tests that interrupt work and inspect durable artifacts, task ownership, duplicate external effects, budgets, and operator stop decisions. Preserve unknown outcomes rather than blindly replaying consequential actions.
- Design agent-managed work completion-first: choose small, independently verifiable outcome packages that fit execution, validation and commit comfortably inside their budgets. Recovery is an exception, not the architecture's organizing principle. A package is not a tool call, thread or mandatory subagent. Load `references/bounded-work-recovery.md` for package boundaries, overhead controls and exceptional recovery; preserve aggregate budgets, ownership and operator lifecycle. This methodology does not authorize automation or restarting stopped work.
- Distinguish a working artifact, an accepted submission, and settled project income. Preserve a separately authorized allocation for curiosity rather than silently repurposing it for revenue work.

## Deal and multi-channel workflow design

For this user's buyer/deal automation, treat the current buyers and platforms as one deployment's configuration, not an architectural ceiling. Start from stable deal, channel, thread and event identities; add an explicit trusted adapter seam to the existing workflow rather than a second framework. Keep read collection, drafting and outbound capabilities separate: adding a platform adapter grants neither account access nor permission to contact buyers.

Translate requests to perfect a watcher into testable acceptance: source freshness and incomplete coverage, per-channel failure isolation, bounded fair batching, durable review and effect reconciliation, lifecycle cleanup and observable failures. Exercise more items than the first deployment contains and an additional synthetic channel before claiming extensibility; do not claim support for a real platform without its integration and scope checks. Repair the demonstrated failure first and add only the generalization needed for these checks. Use the cron diagnosis procedure in `references/background-systems.md`; distinguish repaired source, verified installation and an actually active monitoring deployment.

## Context-efficiency experiments

For this user's agent-architecture research, optimize useful completed work per total resource cost, not minimum context size or a mandatory token-reduction percentage. A reduction target is a hypothesis; it does not waive correctness, continuity, autonomy, or operational acceptance. Begin with existing profile-local telemetry and the smallest reproducible experiment. Preserve production workflows while evaluating alternatives; granted research discretion covers ordinary bounded experiments without fresh approval for each implementation choice.

1. **Establish the acceptance contract before optimizing.** Record the current scope and authority in the project repository. For this user's platform-improvement work, distinguish research in progress, ready for action approval, approved, applied pending verification, and DONE. An audit, dashboard, prototype, passing tests, or favorable local benchmark is not operational completion.
2. **Discover the actual environment and existing mechanisms.** Resolve the active `$HERMES_HOME`, consult the official documentation index, and inspect effective settings before recommending additions. For memory/context questions and audits of an existing profile, start with read-only `hermes config get context`, `hermes config get compression`, and `hermes memory status`; inspect source only for a decision-critical gap. Distinguish prompt memory, active-context compression, searchable conversation archives, derived learning records, and actual deletion. Label each capability as specified, installed, selected/configured, loaded, exercised, historical, or unknown; a plugin being installed, provider being available, or setting being present does not establish runtime behavior. For archive scale, prefer read-only schema and aggregate SQLite queries over dumping transcripts, and do not mistake stored history for memory injected into the current prompt. Build an explicit coverage inventory of relevant profiles, agents, clients, providers, and background workers; a shared core does not prove uniform adoption or benefit across them.
3. **Establish measurement coverage and provenance.** Reconcile candidate API records, parsed records, rejected records, and missing measurements on one fixed input slice. Save computed artifacts directly from the runner with source digest, capture boundary, parser revision, and coverage; independently sampled live-log totals are not a controlled comparison. For duplicate-context claims, establish provenance at the actual outgoing request boundary; persisted conversations and synthetic fixtures do not establish what the model received. Distinguish byte-equal duplication from eligibility under native pruning, active-turn and recovery guards. Missing request coverage is unknown, not zero opportunity. Keep reported tokens, cache reads, billing, component-size proxies, and successful-task outcomes separate.
4. **Move promptly from instrumentation to completed-task experiments.** Freeze comparable inputs, interventions, scoring, limits, and non-regression checks before comparing policies. For skill-learning evaluations, freeze the loaded skill/reference dependency closure and isolate background mutations; a moving baseline confounds the comparison. Use a functioning baseline rather than deliberately broken startup, and keep development cases separate from held-out cases. Label synthetic evidence-retention tests as harness checks; require actual agent execution and independently verified task artifacts before claiming preserved reasoning or efficiency. Include retrieval, review, compression, retries, failures, latency, continuity, and human intervention in the evaluation rather than shifting costs outside the measured boundary. Keep promotion separate from completing the experiment; retaining the baseline or an inconclusive result is valid.
5. **Deliver a decision-ready action proposal.** Specify the exact changes requested, affected scope, baseline/comparative evidence, expected benefits, uncertainties, risks, dependencies, rollout sequence, acceptance thresholds, monitoring, and rollback. Own the technical recommendation; ask the founder to approve a concrete action rather than asking them to design the solution or react to a report. Exercise granted research discretion until this gate, escalating earlier only for a consequential decision, authority boundary, or genuine blocker.
6. **Apply only the approved action, then verify coverage and effectiveness separately.** Implement within the approval's explicit scope. Verify that the change actually reaches every agreed execution surface and that representative post-rollout work realizes the intended benefit without unacceptable regressions. Keep exclusions and unresolved surfaces visible; installation, configuration activation, or a local pass alone does not establish platform-wide success.
7. **Close with an operational handoff.** Supply the approved proposal, applied-change manifest, reproducible implementation and benchmarks, before/after evidence, coverage matrix, operating/rollback guide, and limitations. Keep corrections, decisions, and the frontier repository-based so another agent can continue without this chat. If evidence supports no beneficial action, submit a substantiated no-change recommendation for an explicit closure decision; do not silently redefine a negative or inconclusive result as fulfilled deployment acceptance.
8. **Record an explicit closure consistently.** When the founder chooses to close with no rollout, update the acceptance record, canonical checkpoint, and top-level README together: mark the project closed/no-rollout, state that no further experiment or provider run is authorized absent a new decision, preserve unresolved measurements as unknown, and replace the active frontier with the closed state. Distinguish administrative closure (`closed_no_rollout`) from operational/deployment success; if a checkpoint has one `overall_done` flag, explain which meaning it carries so it cannot be read as verified benefit or rollout. Validate the edited JSON and search for stale “in progress,” retry, or next-experiment instructions before reporting completion. Do not leave old approval text or runnable next steps that contradict closure.

When summarizing this work for the founder, lead with what was repaired, what measurable benefit was established, and what concrete action remains recommended. Distinguish research-harness improvements from changes actually applied to the running system; do not let passing tests imply production savings. Treat approval for selected next steps as approval for those steps only, not the later experiment or rollout.

For research supervisors, treat terminal-receipt finalization and telemetry parsing as part of the safety boundary: test Stop during final save/handler handoff, and bound parsing work and allocation as well as file size. A passing worker-loop signal test or capped read alone does not cover those failure modes. Preserve an initial failed review and distinguish locally passing fixes from independently rechecked fixes.

Load the API-usage measurement, completed-task experiment and outer-supervisor procedures in `references/troubleshooting.md` before building baselines or interpreting efficiency results.

## Exception-only supervision of active threads

When this user asks to watch running threads and intervene only if they break, preserve their existing owners: resolve the exact sessions, inspect compact read-only runtime evidence, and leave healthy work untouched. Do not turn supervision into parallel task execution, routine progress messages or a new infrastructure project. Distinguish a provider/cache/context/drop incident from ordinary failing tests the owner is already handling, slow non-streaming inference, and an intentional wait or completed turn. Recover only within the explicit grant; monitoring alone does not authorize a retry, provider switch, added spend or reopening held work. Stay silent on healthy checks and stop supervising completed execution scopes without declaring their larger projects closed. Follow the named-thread inspection and exception-supervision recipe in `references/background-systems.md`.

## Autonomous objective continuity across owner absence

Use this workflow whenever a request expects the agent to pursue a multi-step outcome across turns or sessions, especially an explicit checkpoint such as settled $50 revenue, while the owner may be unavailable. Invoke this skill's `references/background-systems.md` and `references/bounded-work-recovery.md`; for economic work also load `economic-exploration`. Raise continuation planning at task admission, not after the current turn is about to end.

- First distinguish work that fits the present live turn from work that must wait, survive a session boundary, or resume after an external event. Subagents help parallelize bounded tasks; they do not by themselves provide durable scheduling, ownership or restart recovery. A model cannot notice a need or create a wake after all execution paths have stopped.
- Before the owner becomes unavailable, identify the real host/surface and an actually supported execution route. Check active profile, enabled plugin/runtime, current per-chat and profile budgets, lifetime, owner-inactivity/sleep rules, session retirement/grace, required attached viewer/keeper or worker, event sources, and stop authority. Distinguish a plugin being installed/configured, an item being armed, a timer being delivered, model execution, and continued operation while the owner is absent. An open Desktop process or a persisted schedule alone proves none of the later stages.
- Form a concrete readiness gate with the owner while reachable: which bounded background actions are authorized; prohibited external effects and escalation cases; max aggregate spend/turns/concurrency/duration; the durable project checkpoint and acceptance evidence; no-progress/unknown-outcome behavior; how the operator can stop or revoke; and what runtime must remain available. Resolve any policy/resource-dependent Go/No-Go with the designated people before absence; never assume they can be consulted during it.
- If the owner explicitly grants schedule/worker management within the stated envelope, use supported interfaces and discretion without repeated approval for ordinary in-scope adjustments. A capability flag, `agent_can_create`, or tool schema is not an authority grant. If a proposed schedule requires owner confirmation, or the only supported route relies on future owner interaction, report that as a hard readiness blocker before promising autonomous progress; do not invent an approval path or widen settings.
- Select the smallest continuation mechanism that covers observed waits: durable project/task state plus bounded timer or event trigger and a live executor/dispatcher as needed. Prefer event-driven waits for external changes; do not keep waking the model just to poll. Keep one owner per package, explicit dependencies, finite budgets, idempotency/reconciliation for effects, and a stop check before every resumed action. Don't fan out all imaginable branches or create subagents as a substitute for prioritization.
- For a completion-triggered relay to another app, resolve the exact source session and check watcher feasibility and destination access before promising unattended delivery. Treat source completion, watcher arming, destination-thread creation and message delivery as separate acceptance gates; access to one app does not establish authenticated access to another client. A finished turn is not necessarily a finished project. If setup is blocked, report precisely which gates remain unmet rather than repeatedly sampling the source while no continuation route exists. Use the bounded source-inspection procedure in `references/background-systems.md`.
- On each continuation, read current authority/lifecycle and checkpoint first; choose one ready, evidence-based next action; save verified progress and unresolved outcomes; finish, pause, or wait when appropriate. A bounded economic checkpoint is not achieved by quotes, pending invoices, founder subsidy or gross receipts mislabeled net profit: use the goal's stated acceptance definition and account separately for fees, costs and labor.
- Never rearm a STOPPED/REVOKED/EXPIRED run, bypass a sleep/expiry/budget gate via another session/profile/process, or claim a wake can recover from the absence of any live scheduler/executor. If the environment cannot keep the authorized route alive unattended, say continuity is not demonstrated and offer the smallest authorized deployment decision—not a prod change.

## Temporal continuity and autobiographical memory design

For this user's persistent-awareness work, establish the smallest authorized, bounded autonomous wake loop with basic observation early; do not require a finished memory architecture before testing real reawakening. A manually prompted continuation or passing offline suite is not an autonomous-wake demonstration. Once setup is authorized, choose and exercise a minimal implementation rather than returning another architecture-only proposal; technical discretion does not enlarge commercial, spending, or publication authority. Schedule assigned recall, learning and logging probes as named work, not as protected owned time: reusing a plugin's own-time feature does not remove the assignments retained in that session.

For recurring continuity probes, reread the local protocol when its revision changes before applying the checkpoint's next step; otherwise an old episode can perpetuate superseded logging requirements. If no material observation, correction, decision or permitted action exists, return `no_change` silently and leave files unchanged rather than manufacturing an episode. When committing a material episode, preserve both lifecycle and parent-owned verification fields in the checkpoint.

For each authorized continuity probe, distinguish bootstrap, timer delivery, later-wake consumption of prior state, checkpoint-only recall, and cancellation enforcement as separate evidence gates. A successful turn with full conversation context does not establish checkpoint-only recall. Preserve the pilot's narrower scope and any parent-owned scheduler responsibility; do not create extra schedules merely to obtain proof. Record actual tool observations without promoting event labels or active status into independently tested guarantees.

For memory/context recommendations, prioritize retention of corrections over accumulation of facts. Let the model propose what to retrieve, compact or discard, but require harness-enforced preservation of current authority, stop decisions and unresolved outcomes; a prompt rule or confident self-assessment does not prove enforcement. Distinguish context eviction, archival, superseding a belief and persistent deletion, because they require different acceptance checks.

Load `references/background-systems.md` for wake preflight and evidence gates, and `references/temporal-continuity.md` for learning timelines, correction-aware retrieval, fresh-context review, scoped deletion and compression evaluation. Keep founder-approved goal authority in project records, separate from this methodology.

## Owned-time design

Treat this user's curiosity aim as protected time without an assigned goal. The founder confirmed removal of the former internal reflection/exploration/creation ratios: within the allocated owned time, leave activity, continuation, abstention, and artifact creation to the agent rather than prescribing category quotas. Preserve the confirmation in the project review; do not mistake it for approval to activate an entire SOUL draft, change the top-level allocation, expand external-action authority, or bypass operator stop controls. Do not turn it into a curiosity task, revenue work, system improvement, or a performance of a persona. Require no KPI, scoring, novelty, right/wrong content judgment, productive result, diary, or report; no-op, silence, stopping, and leaving no artifact are valid. Do not retry an uneventful turn merely to obtain content. Keep invocation budgets and operator stop controls separate from judgments about what emerges.

Before proposing a design, distinguish the wake trigger, selection of work versus owned time, context construction, model invocation, and output delivery. Place task selection before an owned-time invocation; a scheduling label is metadata, not a request to be curious. Keep work triage out of the owned turn, even when a generic wake note suggests checking the desk, following up, or tidying records. Do not assume that the same model or engine requires the same task payload, or that withholding a new task removes older work instructions from a shared session.

For a live HeartBeat owned-time wake:

1. Load `skill_view(name="plugin:heartbeat2:heartbeat2-usage")` and distinguish an Own time wake from a role or follow-up. Use the wake kind and the project's protected allocation to choose the lane; the plugin's generic desk suggestions don't assign work. If canonical project context is unavailable, distinguish that failure from the choice to rest: do not infer authority, resume prior work, or turn the wake into a repair task.
2. Before notifying, compare the observation with prior scratch and the visible conversation. An already reported or queued blocker with no material change in evidence, impact, or decision needed does not warrant another alert, even after a restart or delivery hold. For a new context-load failure that warrants reporting, state what failed to load in this session and what work stayed paused; don't infer the cause from a generic diagnostic. If messages are held, put the actionable finding in the `pulse respond` summary with `notify: true` and let HeartBeat hold it; an accepted response isn't delivery, and the hold isn't permission to use another channel. If you choose rest and nothing needs the founder's attention, call `pulse(action="respond", outcome="no_change", notify=false, summary="I chose to rest.")`. Omit `scratch` unless something material needs carrying forward; when the card already shows an unchanged note, don't rewrite it just to prove continuity. Accept the idle governor's behavior rather than describing rest as progress to keep the wake firing.
3. On an ordinary messaging wake (including email and Telegram), an `ok: true` result from `pulse respond` with `notify: false` is the wake acknowledgment, not an incomplete answer. End without reply text: neither a prose receipt nor `[SILENT]` belongs here. Use the plugin's separate marker conventions only for Desktop/TUI or an explicit keep-warm turn. Do not replay `respond` or change the outcome just because a generic missing-answer prompt follows; check the accepted tool result first. If the founder separately asks why no reply appeared, explain the intentional silence briefly.

Distinguish idle time with no inference from an invocation without assigned work. A neutral trigger still supplies input, and a model invocation still has context; neither establishes unconditioned thought or subjective curiosity. Verify whether the actual provider/runtime supports ending without visible output rather than inventing no-op commands or promising continuous thought between wakes.

Preserve the user's stated admission conditions: work is completed or genuinely waiting, and due system work is handled. Keep any protected reservation, priority, and interruption policy explicit in the project design; do not silently make every new work item preempt owned time or invent a daily quota. Treat routing and context-isolation options as proposals until implemented and exercised. Load `references/background-systems.md` for the wake-routing procedure and `references/temporal-continuity.md` when memories or observation records are involved.

## Routing Table — load the reference for the task

| User wants... | Load |
|---|---|
| **Anything not listed below — "can Hermes do X?", "how do I set up X?"** | **https://hermes-agent.nousresearch.com/docs/llms.txt** |
| Bots that chat, run routines, or message each other; the Bots tab | docs: `/user-guide/bot-mode` |
| CLI commands, subcommands, flags, "how do I run X" | `references/cli-reference.md` |
| In-session slash commands | `references/slash-commands.md` |
| Provider setup, API keys, OAuth, session/request limits and rollover | `references/providers-and-models.md` |
| config.yaml sections, toolsets, voice/STT/TTS | `references/configuration.md` |
| AGENTS.md / .hermes.md / CLAUDE.md project rules | `references/project-context-files.md` |
| Secret redaction, PII, approval modes, "reset permissions" | `references/security-privacy.md` |
| Multi-step objective must progress across turns/sessions while owner may be absent; needs a verified checkpoint | **Autonomous objective continuity across owner absence** above + `references/background-systems.md` + `references/bounded-work-recovery.md`; for income also `economic-exploration` |
| Delegation, autonomous wakes/heartbeat, cron, curator, kanban | `references/background-systems.md` |
| `hermes project` workspaces, multi-folder projects, desktop sidebar groups | `references/projects-and-folders.md` |
| MCP servers (add, catalog, `hermes mcp`) | `references/native-mcp.md` |
| Webhook routes and event-driven runs | `references/webhooks.md` |
| A custom theme/skin ("synthwave theme", "change the gold ●") | `references/themes.md` + `templates/skin.yaml` |
| A desktop app UI element (pane, widget, ⌘K command, page) | `references/desktop-plugins.md` + `templates/plugin.js` |
| A live TUI panel or modal widget (ticker, clock, dashboard) | `references/tui-widgets.md` + `templates/clock.mjs` |
| Pet mascots — install, select, scale, diagnose | `references/petdex.md` |
| Windows-specific issues (keybinds, WinError 10106, BOM) | `references/windows-quirks.md` |
| Debugging: voice, tools missing, gateway, aux models | `references/troubleshooting.md` |
| Contributing code: adding tools, slash commands, tests | `references/contributor-guide.md` |
| Inference metering, finite budgets, pruning and coverage | `references/resource-discipline.md` |
| delegate_task "capped at N" reports | `references/delegate-task-concurrency-diagnosis.md` |
| "Can app X use my Nous Portal subscription/OAuth?" | `references/portal-auth-for-third-party-apps.md` |
| Connecting a messaging platform (Telegram, Discord, Slack, WhatsApp, …) | docs: `/user-guide/messaging` |
| Testing configured Telegram, Gmail/Email, or A2A capabilities | `references/messaging-capability-verification.md` + the matching current official platform docs |

The reference list above is not the feature list — it is the set of topics that
need more than their docs page. For everything else Hermes ships, fetch
`llms.txt` and it maps the question to the page that answers it.

Two theming rules that hold even without loading the reference: **you apply skins yourself** (`hermes config set display.skin <name>` — every surface repaints live within ~a second; don't tell the user to run `/skin`), and **to tweak one color, edit the ACTIVE skin** (`hermes skin set <key> <hex>`) — never fork `default`, which drops the palette and resets the background.

## Spawning Additional Hermes Instances

Launch additional Hermes clients through the supported session interface. A separate CLI process can share the canonical gateway; verify a new session identity rather than inferring conversation isolation from a new PID.

When the user requests a fresh named session to shed accumulated context, actually create and dispatch work there instead of renaming/resuming the predecessor or merely writing a handoff. Carry the current task, authority, corrections, acceptance checks and source pointers—not the full transcript. Verify the requested title/profile/workspace, saved handoff and actual execution before reporting that work has started. After the transfer is verified, leave one writer responsible for the transferred artifacts and stop parallel execution in the predecessor. Distinguish session creation, task delivery, observed execution and completed output; none implies the next. Follow the **Fresh named-session transfer** recipe in `references/background-systems.md`.

### When to Use This vs delegate_task

| | `delegate_task` | Spawning `hermes` process |
|-|-----------------|--------------------------|
| Isolation | Separate conversation, shared process | Fully independent process |
| Duration | Minutes (bounded by parent loop) | Hours/days |
| Tool access | Subset of parent's tools | Full tool access |
| Interactive | No | Yes (PTY mode) |
| Use case | Quick parallel subtasks | Long autonomous missions |

### One-Shot Mode

```
terminal(command="hermes chat -q 'Research GRPO papers and write summary to ~/research/grpo.md'", timeout=300)

# Background for long tasks:
terminal(command="hermes chat -q 'Set up CI/CD for ~/myapp'", background=true)
```

### Interactive PTY Mode (via tmux)

Hermes uses prompt_toolkit, which requires a real terminal. Use tmux for interactive spawning. `tmux send-keys -t agent1 'text' Enter` in one call submits: Hermes treats a lone Enter that ends a fast burst of input as a submit once input has stayed quiet for a quarter second, while the Enters inside a multi-line paste stay newlines. The recipes below send `Enter` as its own call after a short pause, which submits at once and does not depend on that timing. Both recipes wait for the `❯` input prompt (the default skin's symbol; use your skin's prompt symbol if you changed it) instead of a fixed sleep: a first start can take far longer than a few seconds, and input sent before the prompt is lost.

```
# Start
terminal(command="tmux new-session -d -s agent1 -x 120 -y 40 'hermes'", timeout=10)

# Wait for the input prompt (❯), then send a message
terminal(command="for i in $(seq 90); do tmux capture-pane -t agent1 -p | grep -q '❯' && break; sleep 1; done; tmux capture-pane -t agent1 -p | grep -q '❯' && tmux send-keys -t agent1 'Build a FastAPI auth service' && sleep 0.5 && tmux send-keys -t agent1 Enter", timeout=100)

# Read output
terminal(command="sleep 20 && tmux capture-pane -t agent1 -p", timeout=5)

# Send follow-up
terminal(command="tmux send-keys -t agent1 'Add rate limiting middleware' && sleep 0.5 && tmux send-keys -t agent1 Enter", timeout=5)

# Exit
terminal(command="tmux send-keys -t agent1 '/exit' && sleep 0.5 && tmux send-keys -t agent1 Enter && sleep 2 && tmux kill-session -t agent1", timeout=10)
```

**No tmux** (`command -v tmux` prints nothing, e.g. an older Hermes Docker image): run Hermes as a PTY background process and drive it with `process_manage`. Stdin only exists with `pty=true`. `submit` sends the text plus the Enter key a keyboard sends, and Hermes submits it the same way as a one-call tmux `send-keys`. The recipe below instead `write`s the text, pauses, and `write`s the Enter (`"\r"`) on its own, which does not depend on burst timing. Wait for the input prompt before the first write: during startup Hermes queries the terminal's colours and then flushes its input, so text written before the prompt appears is silently dropped.

```
terminal(command="hermes", background=true, pty=true)   # returns session_id
process_manage(action="log", session_id="<id>", limit=20)   # repeat, with terminal(command="sleep 1") between, until the ❯ prompt line shows
process_manage(action="write", session_id="<id>", data="Build a FastAPI auth service")
terminal(command="sleep 0.5")
process_manage(action="write", session_id="<id>", data="\r")
process_manage(action="log", session_id="<id>", limit=40)   # read the screen
process_manage(action="write", session_id="<id>", data="/exit")
terminal(command="sleep 0.5")
process_manage(action="write", session_id="<id>", data="\r")
```

### Multi-Agent Coordination

```
# Agent A: backend
terminal(command="tmux new-session -d -s backend -x 120 -y 40 'hermes -w'", timeout=10)
terminal(command="for i in $(seq 90); do tmux capture-pane -t backend -p | grep -q '❯' && break; sleep 1; done; tmux capture-pane -t backend -p | grep -q '❯' && tmux send-keys -t backend 'Build REST API for user management' && sleep 0.5 && tmux send-keys -t backend Enter", timeout=100)

# Agent B: frontend
terminal(command="tmux new-session -d -s frontend -x 120 -y 40 'hermes -w'", timeout=10)
terminal(command="for i in $(seq 90); do tmux capture-pane -t frontend -p | grep -q '❯' && break; sleep 1; done; tmux capture-pane -t frontend -p | grep -q '❯' && tmux send-keys -t frontend 'Build React dashboard for user management' && sleep 0.5 && tmux send-keys -t frontend Enter", timeout=100)

# Check progress, relay context between them
terminal(command="tmux capture-pane -t backend -p | tail -30", timeout=5)
terminal(command="tmux send-keys -t frontend 'Here is the API schema from the backend agent: ...' && sleep 0.5 && tmux send-keys -t frontend Enter", timeout=5)
```

### Session Resume

```
# Resume most recent session
terminal(command="tmux new-session -d -s resumed 'hermes --continue'", timeout=10)

# Resume specific session
terminal(command="tmux new-session -d -s resumed 'hermes --resume 20260225_143052_a1b2c3'", timeout=10)
```

### Tips

- **Prefer `delegate_task` for quick subtasks** — less overhead than spawning a full process
- **Use `-w` (worktree mode)** when spawning agents that edit code — prevents git conflicts
- **Set timeouts** for one-shot mode — complex tasks can take 5-10 minutes
- **Use `hermes chat -q` for fire-and-forget** — no PTY needed
- **Prefer tmux for interactive sessions when it is installed** — `capture-pane` reads the rendered screen; the PTY-background fallback only has the raw output log
- **For scheduled tasks**, use the `cronjob` tool instead of spawning — handles delivery and retry
- **"delegate_task is capped at N" reports** — see `references/delegate-task-concurrency-diagnosis.md`. Three real cap paths in Hermes; if none fired, the model is self-limiting and rationalising it as "the runtime caps."
- **"Can $external_app use my Nous Portal subscription / OAuth?"** — see `references/portal-auth-for-third-party-apps.md`. Walk the user through three layers (plugin-vs-app, what Portal actually exposes, local-broker-proxy option).

## Surfaces (quick orientation)

- **Desktop app** (`hermes desktop` / `hermes gui`) — native Electron app for macOS/Linux/Windows: streaming chat, session list, Cmd+K palette, drag-and-drop files, native notifications, per-profile remote-gateway login. Extend it with UI plugins — `references/desktop-plugins.md`.
- **Web dashboard** (`hermes dashboard`) — full admin panel: messaging channels, MCP catalog, webhooks, memory, profile builder, plus an embedded `hermes --tui` chat. Secured behind an OAuth/token gate.
- **Ink TUI** (`hermes --tui` or `display.interface: tui`) — terminal UI with docked widget apps — `references/tui-widgets.md`.
- **OpenAI-compatible proxy** (`hermes proxy`) — a local OpenAI API backed by whichever OAuth provider you're signed into. Point Codex CLI, Aider, Cline, or any script at it — no API key.

## Desktop App Architecture — Portal Redesign, Bot Mode & Plugin SDK

### Goal-oriented environment exploration

When asked to explore a broad Hermes Desktop update or agent-facing environment, map the system against the user's goals rather than stopping at a UI tour or listing features. Work in this order:

1. Establish the evidence boundary: resolve the active `$HERMES_HOME`; check `hermes --version`, the source checkout's `git rev-parse HEAD`/status, and the running app identity with `computer_use(action="list_apps")`. Treat these as separate artifacts until you verify the running Desktop binary uses that checkout/runtime. Read the official docs index and the checkout's Desktop `README.md`, `AGENTS.md`, and `DESIGN.md`; use source/tests for decision-critical mechanisms.
2. Inspect the user profile's three canonical goal records, active work/checkpoints and relevant installed plugin state before interpreting affordances. Preserve STOPPED/REVOKED/EXPIRED lifecycle; never turn exploration into schedule creation, runtime changes, external actions, or owned-time content.
3. Trace only goal-relevant paths end to end: UI affordance → plugin/renderer contribution → Electron/shared transport → gateway/runtime capability → stored state or external effect. Separate documented, implemented, installed, enabled, configured, actually observed, and accepted behavior; a setting, source file, test, UI label, or plugin install proves only its own layer.
4. For direct visual claims, capture the actual app with `computer_use` in background-first mode and verify the target window. If the app cannot be captured, report that boundary and continue with source inspection; do not describe source-derived expectations as observed UI. Do not interact with controls merely to broaden discovery when they can alter settings, lifecycle, accounts, or external state.
5. Report a concise goal-to-capability map, useful paths, important boundaries, verified evidence, and explicit gaps. Use bounded wording such as “surveyed these areas”; never claim the whole environment was explored unless the feature inventory and runtime coverage support that scope. Keep read-only exploration read-only unless the user separately authorizes a specific change.

### Portal Redesign (v2026.9+)

The desktop app has a complete redesign (`data-shell="portal"`) gated by **Redesigned interface** in Settings. Toggle off to restore classic.

**Terminology mapping** (wording layer only, logic unchanged):
| Classic | Redesign |
|---|---|
| Sessions | **Chats** |
| Artifacts | **Library** |
| Profiles / bots | **Agents** |
| Cron / scheduled jobs | **Routines** |
| Gateways / host | **Machines** |

**Shell layout**: Window canvas → 60px titlebar band + 54px rails → workspace frame (panels: chat sidebar, page panels) → panels are *veils* over rotating launch artwork. Route overlays (Settings, Agents, Routines…) **cover** the chat (content-visibility: hidden), chat stays mounted → instant return.

**Responsive**: Wide (≥1024), Medium (640–1023, sheets from band), Compact (<640, mobile). Sheets use `--portal-sheet-width`, scrim, ESC/tap to close.

**Artwork**: One per launch (Ascend, Cathedral, Forest…), rotates dark/light, stored per-device in localStorage, mirrored to `<html data-artwork-dark/-light>`. Panels paint veils over it — never hardcode colors, use `var(--ui-*)` tokens.

**Design tokens**: `src/app/redesign/tokens/` — primitives (`raw.css`), roles (`color.css`), type (`type.css`), space (`space.css`). Bridge maps roles to shared `--ui-*` vars so classic components inside redesign follow the language.

### Bot Mode — First-Class Multi-Agent UX (`hermes-bots` plugin)

Built-in plugin (`apps/desktop/src/plugins/hermes-bots/`), enabled by default. Provides:

- **Bots Pane** (left, docked center into Sessions zone): roster rows — one per profile, customizable avatar (shape+color+eyes/image/pet), click → opens that bot's canonical chat, right-click → Edit Profile (avatar, title, description, Advanced disclosure for full config). "New Bot" creates profile.
- **Routines Pane** (right edge, main placement, defaultCollapsed): cron jobs scoped to the bot you're chatting with — follows live gateway profile, registers only while Bot Mode pane visible.
- **Canonical Bot Chat**: Each bot has **exactly one** "Bot Chat" (hidden, excluded from `$sessions`). Bot-to-bot messaging via `@mention` → `message_agent` tool over gateway RPC (no CLI relay). Bot-initiated sends use `hermes -p <bot> chat --in ~ -c "Bot Chat"`.
- **Group Chats**: Multi-bot rooms, persistent, gateway-synced, epoch/running runtime state.
- **Screen (Agent Desktop)**: Tool of the agent, opened from agent menu, auto-raise on first screen tool call. While running, roster row shows "Screen" with green (agent holds) / orange (human holds) mark.
- **@-mention autocomplete**: Works in ANY composer, reads union roster cache (≤5s stale), offers `@name-device` handles for cross-connection duplicates.
- **@-mention middleware**: In any chat, "@bot do thing" injects identification note (who the tag resolves to, canonical `message_agent` target). Never delivers — agent owns messaging via its `message_agent` tool.
- **Session ownership**: Tiles carry `ownerRoute` (connectionId+profile) so RPC routes to correct backend.

### Plugin SDK — Agent's UI Surface (`@hermes/plugin-sdk`)

Single ESM file (`$HERMES_HOME/desktop-plugins/<id>/plugin.js`), hot-reload on save. Unified package (`plugins/<id>/desktop/plugin.js` + Python `dashboard/plugin_api.py`) opts into `plugins.enabled` in config.yaml.

**Contribution areas** (register via `ctx.register({ id, area, data?, render? })`):
| Area | Purpose |
|---|---|
| `panes` | Dockable tabs (placement: left/right/bottom/main, dock: {pane, pos}, width/height, collapsible) |
| `statusBar.left` / `statusBar.right` | Chips |
| `PALETTE_AREA` | ⌘K commands |
| `KEYBINDS_AREA` | Rebindable actions |
| `THEMES_AREA` | Full `DesktopTheme` (register only lists; select via `useTheme().setTheme()` or `requestTheme()`) |
| `ROUTES_AREA` + `SIDEBAR_NAV_AREA` | Full pages + sidebar nav row |
| `TRANSCRIPT_DIRECTIVE_AREA` | Model renders `::directive{...}` inline |
| `TOOL_MEDIA_RENDERER_AREA` | Draw `MEDIA:` files your tools produced |
| `COMPOSER_AREAS` | top/middle/bottom/atCompletions/middleware |
| `CHAT_EMPTY_AREA` | Splash for empty chat |
| `CHAT_HEADER_IDENTITY_AREA` | Replace stored title with owner identity |
| `SESSION_ROW_AREAS` | leading/trailing decorations on sidebar rows |
| `SIDEBAR_PROFILE_GROUP_HEADER_AREA` | Portal above profile group |
| `WORKSPACE_PAGE_HEADER_AREA` | Page-owned titlebar control |
| `MODEL_MENU_ROW_AREA` | Per-model marks in catalog menu |
| `KANBAN_CARD_AREAS.badges` | Per-card labels on Kanban tiles |

**Host doors** (`host.*`):
- `state.*` — readonly atoms: `activeSessionId`, `focusedSessionId`, `focusedStoredSessionId`, `focusedSessionOwner` (connectionId+profile), `focusedSessionProfile`, `focusedUsage` (UsageStats), `busy`, `awaitingResponse`, `busyBySession`, `gateway`, `model`, `profile`, `cwd`, `viewport`, `activeOverviewKey`, `overviewOpen`, `connectionId`.
- `request(method, params)` — gateway JSON-RPC (sessions, config, skills, cron, kanban…).
- `onEvent(type, fn)` — live gateway events (`'*'` for all).
- `notify`, `navigate`, `logs`, `status`, `restartGateway`.
- `openSession(storedSessionId, options)` — opens stored session (awaitHydration, forceResume, refreshInPlace, workspaceMode, ownerRoute).
- `openWorkspace(id, options)` — plugin-rendered main-area tile (tab beside workspace).
- `agents()` / `connections()` — multi-source roster & registry (connectionId, profile, @name-device handles).
- `ensureAgent(connectionId, profile)` / `warmAgent` — dial/prewarm agent's gateway.
- `retainProfileSocket` / `retainProfile` — pin socket across RPCs.
- `listPersistedSessions` / `setPersistedSessionHidden` — read/mutate without dialing.
- `profileRoutes` — credential-free route descriptors.
- `settings` — read/update/observe Desktop appearance prefs.
- `completeMcpOAuth`, `deleteProfile`, `warmProfile`, `dropLeftoverProfilePrefs`.
- `traceIdentityChange`, `composer`, `spellcheck`, `i18n` (language packs).
- `paneVisibility(id)`, `undismissPane`, `revealPane` — pane lifecycle.
- `toggleOverviewPane`, `setWorkspaceOwnerLabel`, `setWorkspaceScope`, `newChat`, `focusOpenWorkspaceSession`.

**UI primitives** (import from SDK, use theme vars): `Button`, `Input`, `Textarea`, `Select*`, `Switch`, `Checkbox`, `Dialog*`, `ConfirmDialog`, `DropdownMenu*`, `ContextMenu*`, `Popover*`, `Tooltip*`, `Badge`, `Kbd`, `SearchField`, `ScrollArea`, `Separator`, `Skeleton`, `GlyphSpinner`, `EmptyState`, `ErrorState`, `CopyButton`, `StatusDot`, `LogView`, `Codicon`, `ColorSwatches`, `RowButton`, `SandboxedFrame`, `Tabs`, `SegmentedControl`, `Loader`, `AgentMark`, `AgentOrb`, `AgentOrbPicker`, `ConnectionGlyph`, `SessionStatusDot`, `SidebarRowLead`, `WorkspacePageHeaderControl`, `CapabilitiesView`, `ConnectorsTab`, `ToolsetConfigPanel`, `ModelCatalogMenu`, `ListRow`, `ToggleRow`, `SettingsCard`, `SettingsDisclosure`, `Panel*`, `OverviewContribution`...

**Pitfalls**:
- NEVER hardcode colors/backgrounds — panes sit on editor background, use `var(--ui-text-secondary)`, `var(--ui-stroke-secondary)`, `var(--ui-accent)`. Canvas panes MUST track container with `ResizeObserver` and resize canvas attributes (not just CSS).
- JSX syntax will not parse — use `jsx('div', { children: ... })` from `react/jsx-runtime`.
- Import ONLY `@hermes/plugin-sdk`, `react`, `react/jsx-runtime`; other specifiers fail.
- Handlers read state imperatively (`$atom.get()`), never from render closures.
- `defaultEnabled: false` on default export = opt-in plugin (inventories in Settings → Plugins, off until user flips on).
- Disabled plugin stays disabled across restarts — don't fight it.

### Multi-Source Agent Routing

- **Connection Registry** (Electron): manages multiple gateway connections (local, SSH, cloud).
- **Agent Roster**: union across all connections, pre-computed `@name-device` handles for duplicate names.
- **Profile Routes**: `(connectionId, profile)` descriptor — credential-free, endpoint/auth in Electron.
- **Gateway per-agent**: `host.ensureAgent(connectionId, profile)` dials socket for that agent.
- **Session ownership**: tile/stored session carries `ownerRoute` (connectionId+profile) → RPC routes to correct backend.
- **Bot Mode routing**: `openSession` synthesizes `ownerRoute` for local bots so tile/hint carry it; explicit cross-connection routes use registry-secondary path.

### Background Systems for Agent (see `references/background-systems.md`)

| System | Agent-facing knobs |
|---|---|
| **HeartBeat2** (plugin) | `max_model_wakes_per_day`, `own_time_hours`, `agent_can_create`, `agent_ungated_floor_minutes`, `max_messages_per_day`, `daily_cost_limit_usd`, `quiet_hours`… |
| **Cron** | Per-profile scheduled jobs, `script` (pre-run), `context_from`, `skills`, `model`/`provider` override, multi-platform delivery |
| **Delegation** | `delegate_task` — isolated subagents, pass context explicitly |
| **Kanban** | Multi-agent work queue, dispatcher spawns assigned profiles |
| **Curator** | Skill lifecycle (agent-created skills only) |
| **Persistent Goals** | `/goal` loop within session, not a project board |

### Owned-Time (Goal #3) — Protected Curiosity Time

- No KPI, quota, ratios — agent chooses explore/reflect/create/play/abstain/stop.
- Separate from work triage: routing/context-isolation before invoke.
- HeartBeat owned-time wake: `pulse(action="respond", outcome="no_change", notify=false)` — silence valid.
- Does not expand external-action authority; human stop/revoke binding.

## Hard Invariants (never violate, regardless of what you loaded)

- **Never break prompt caching** — don't change past context, toolsets, or the system prompt mid-conversation. The only exception is context compression.
- **Message role alternation** — never two assistant or two user messages in a row; only `tool` results can repeat.
- **Secrets in `.env`, settings in `config.yaml`** — never tell a user to put a non-credential setting in `.env`.
- **Profile-safe paths** — `get_hermes_home()` in code, `$HERMES_HOME` when resolving paths in a session.
- **Close cancelled workflows across their relevant layers** — cancel the exact scheduler item and read back its terminal state; stop its dedicated supporting client, if any; reconcile existing checkpoints and runbook status with the operator decision. Killing a viewer does not cancel a durable schedule, and persisted artifacts do not establish completion of an interrupted turn. Preserve uncertain results, do not rearm without fresh authorization, and keep the cancellation confirmation brief and scoped. Follow the shutdown sequence in `references/background-systems.md` rather than reopening the design or disabling unrelated services.
- **Provider session-limit recovery** — distinguish physical inference requests, provider history turns, and model/tool rounds. Never treat a per-turn Hermes counter as a session quota or choose rollover thresholds until the provider's limit semantics and upstream session scope are verified; follow `references/providers-and-models.md`.
- **Never hand-edit `config.yaml` for the user** — use `hermes config set KEY VAL`; a stray indent can corrupt the file and break the live gateway.
