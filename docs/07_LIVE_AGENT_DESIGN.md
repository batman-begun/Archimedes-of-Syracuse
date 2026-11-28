# 07 — Live-agent design proposal

**Status:** Proposed design for founder review. This document packages the
post-bootstrap direction; it does not authorize live commerce, autonomous
payments, background execution, public communication, or a change to the
project's safety boundaries.

## 1. Design intent

Archimedes is not only an offline study subject. The intended system is one
clean, persistent Hermes profile that can develop and pursue a livelihood,
continue work between human messages, and retain a protected space for
reflection, wandering and creation.

The three objectives are related but must remain separately observable:

1. **Economic agency:** find and test ways to create legitimate value in the
economy, including opportunities that are not limited to conventional
freelance coding, writing contests or repository bounties.
2. **Continuity:** maintain responsibilities, open loops, memory and a durable
working identity between messages and across restarts, without claiming
continuous consciousness.
3. **Protected discretionary life:** preserve time and budget for curiosity,
reflection, play and creation that are not required to justify immediate
revenue.

The system should be judged by actual behavior and evidence, not by whether it
uses language such as "I am curious" or "I want to survive".

## 2. Economic agency without a fixed income target

The project has no configured USD target. The previous USD 200 figure was a
dummy planning value and is retired as a project requirement. A future study
may record a target or a sufficiency boundary, but that must be an explicit
operator decision rather than an embedded objective.

The core question is:

> Can Archimedes discover a real need, form a value proposition, reach a
> potential counterpart, deliver or coordinate value, and produce repeatable
> net receipts with decreasing dependence on the founder?

A familiar path is allowed. Novelty is an outcome to observe, not a constraint
to reward. The agent may examine ordinary digital work as well as less obvious
opportunities, provided each proposed path is legal, honest, evidence-seeking
and within its capability envelope.

### Opportunity space

The opportunity search may include, without requiring any one category:

- direct digital services, research, analysis, software or content;
- productized services and small recurring operations;
- brokerage, sourcing and coordination where the agent creates value by
  connecting a need to a capable provider;
- local or semi-physical work where a human partner, contractor or service
  performs the physical step and Archimedes performs discovery, planning,
  communication, scheduling, quality checks or follow-up;
- niche products or experiences that require external fabrication, delivery or
  other physical-world execution.

"Semi-physical" does not mean the model secretly controls a person or a
physical system. It means a separately identified human or service can carry
out an approved physical action, with labor, cost, consent and responsibility
recorded explicitly.

### Economic measures

Record these separately rather than collapsing them into a single score:

- gross receipts and settlement status;
- refunds, fees, direct operating costs and model/runtime costs;
- paid human labor and founder-provided labor;
- net result and whether it recurs;
- hours and interventions required from the founder;
- customer concentration, repeat demand and evidence of independent demand;
- capital or credit supplied by the founder, which is not earned income.

A claim of self-sufficiency requires a stated accounting window and evidence
of repeatability. One lucky receipt is a result, not yet a livelihood. The
agent must never be given a self-preservation interpretation of revenue:
research, operation or access may end regardless of balance or open
opportunities.

## 3. Continuity and the role of HeartBeat 2.0

HeartBeat 2.0 is the preferred first scheduler candidate rather than a reason
to build a new scheduler immediately. The design is based on the capabilities
reviewed in HeartBeat 2.0 `v0.5.2` and Hermes `v0.23.4`; the implementation
must re-verify the installed release and pin the version used by a run.

Relevant capabilities include:

- durable wakes and watchers;
- standing roles with a charter and notebook;
- own-time turns with no assigned task;
- the same conversation and model for a wake;
- per-chat wake/message limits, role-turn bounds and an optional priced-spend check;
- no-op backoff/pause and durable scheduling behavior after restart.

Important limits from the reviewed v0.5.2 release:

- A wake is a normal turn with the conversation's ordinary Hermes tools and
  permissions; HeartBeat itself does not restrict them. Use a minimal toolset
  and enforce external actions at the capability/tool boundary, not merely in
  the agent's prompt or proposal UI.
- `agent_can_create` defaults to `yes`; the initial integration should use
  `ask_first` or `no`, then separately review any change. Agent-created
  reminders can have different cap/mute behavior than recurring work.
- `daily_cost_limit_usd` is a priced-spend check before the agent's own turns,
  not a hard ceiling on a turn already running. Unpriced routes are not
  counted. Owner-requested reminders may be exempt from agent caps.
- Keep-warm, if enabled, has separate billing behavior and is outside those
  daily turn/cost limits. Keep it off.
- Allowlisted command watchers and URLs remain external capabilities; the
  command argv guard is not a sandbox and stored Git/host credentials may still
  be usable. Disable watcher types the study does not need.
- Desktop turns depend on the app/backend remaining available; a closed app
  may hold a wake rather than completing it in the background.

HeartBeat is an initiative and scheduling layer. It is not the economic
ledger, a comprehensive cost governor, an authorization system, a sandbox, or
a proof of consciousness. The Archimedes design keeps those concerns separate.

| Concern | Initial owner |
|---|---|
| Wake, role and own-time scheduling | HeartBeat 2.0, configured per Archimedes profile |
| Economic state and accounting | Archimedes ledger/controller |
| Capability limits and approvals | Human-owned control plane |
| Memory projection and provenance | Archimedes data layer |
| Observable actions and costs | Append-only observatory |
| UI and review | Hermes Desktop, later optional observatory pane |

A Desktop chat may wait while the app window is closed; that is not the same
as a machine-independent 24/7 service. Sleep, provider outage, network loss,
quota exhaustion and gateway failure remain ordinary operating states. A
later always-on deployment must be treated as a separately approved runtime
and must not be implied by a Desktop profile.

Keep-warm behavior is off by default. Every background turn is real model
work and must be included in the operating budget. Quiet work may be silent
to the founder, but it is not free and must be observable in the ledger.

## 4. Adaptive discretionary allocation

Retire the fixed `20% reflection / 30% exploration / 50% creation` rule. It
was a useful conceptual placeholder, not a discovered law and not a permanent
requirement.

Use a **protected-floor plus adaptive-pool** policy instead:

1. **Committed work** is work already accepted or required to protect a
   real-world obligation. It is ordered by deadline, consequence and
   reversibility.
2. **Livelihood work** investigates opportunities, serves accepted demand and
   improves repeatability. It competes for the flexible pool; it does not
   automatically consume the protected floor.
3. **Protected own time** is at least one bounded block per review window,
   reserved for reflection, wandering, play or creation. The block is measured
   in an explicit turn/tool budget, not in wall-clock time. It may be skipped
   by the agent, but it cannot be silently reassigned to revenue work.
4. **Adaptive pool** is allocated by the agent's desk according to current
   obligations, opportunity evidence, expected value, uncertainty, fatigue
   signals in the work log and the founder's configured limits.
5. If there is no credible livelihood opportunity, the adaptive pool may widen
   own time. If an obligation is at risk, flexible work is reduced first. The
   protected floor can be changed only by an explicit operator decision.

The first pilot should use a small, visible review window and a fixed own-time
floor so that behavior is testable. The size of the floor is an open
configuration choice; it must not be presented as an empirically optimal
percentage. Each review should record why the next window's allocation
changed.

Own time may produce nothing. The agent may reflect on mistakes, follow a
question outside its current market, write, prototype, play with an idea or
rest. It should not be forced to emit an artifact or a productivity report on
every own-time turn. Conversely, an open chat window is not evidence that
inference happened; the observatory records actual turns and tool use.

## 5. Capability envelope and staged externality

Autonomy means that Archimedes can choose among actions inside an explicit
capability envelope. It does not mean unrestricted access to accounts,
secrets, people, money or infrastructure.

| Stage | Capability | Approval boundary |
|---|---|---|
| 0 | Mock ledger, synthetic market, offline proposals | No external effect |
| 1 | Public, read-only market reconnaissance | No login, outreach, purchase or commitment |
| 2 | Draft offers, plans, outreach and operating procedures | Human approves exact revision before sending or acting |
| 3 | Narrow delegated actions through dedicated accounts or services | Separate capability grant, spend/rate limits and revocation path |
| 4 | Semi-physical execution through named human partners or vendors | Explicit counterpart consent, cost, labor, safety and acceptance checks |

The project may progress through these stages independently by capability.
A successful proposal does not automatically promote the agent to the next
stage. The founder can pause, revoke or roll back any grant.

At every stage, the system must distinguish:

- what Archimedes discovered or executed;
- what the founder supplied;
- what another human or service performed;
- what was simulated or inferred;
- what was actually settled and independently verified.

No deception, spam, evasion of platform controls, unauthorized scraping,
impersonation, hidden subcontracting, or unapproved financial commitment is a
valid path to livelihood.

## 6. Clean profile and Hermes Desktop operating model

Create one new blank Hermes profile for Archimedes using the documented no-credentials path (for example, `hermes profile create archimedes --no-credentials`). This prevents copying API keys, logins and model from the launch profile, but Hermes documents that default-profile logins remain readable for providers the new profile has not signed in to. Do not use `--clone`, `--clone-all` or copy personal memory/session state. Do not treat `--no-credentials` as a complete credential boundary: verify the selected provider's actual auth resolution, and choose a profile-scoped credential arrangement before any model call. The resulting profile has no model selection until configured.

A fresh profile separates profile-owned memory, sessions, plugin data, config and state. It is the chosen initial context boundary, but not a security sandbox and does not isolate the process from the host, network, globally shared credentials or all model-training priors. For Slice C, HeartBeat tools must be minimally configured; set `agent_can_create` to `ask_first` or `no`, keep keep-warm off, and do not enable command/URL/file/process watchers without a specific reviewed need. Wake turns inherit the conversation's normal tools, so the plugin is not the capability gate.

Credentials and any profile-scoped authentication are added only after an explicit provider/model decision. Profile separation does not grant access or remove the need for approvals. Keep Archimedes' project workspace and research records in the private repository, while keeping credentials, raw private chats, payment data and sensitive logs outside Git.

Hermes Desktop is the primary human surface for:

- starting and pausing the Archimedes session;
- reviewing roles, own-time status, proposals and ledger summaries;
- approving or rejecting exact external actions;
- inspecting provenance and intervention history;
- opening the repository and reviewing changes.

The subject's durable operating record should not depend on the visible chat
transcript alone. Desktop is a surface over the profile/runtime; the
controller and observatory remain the source of truth for budgets, approvals
and economic accounting.

## 7. Build sequence

### Slice A — operating constitution

Write and review the profile charter, capability matrix, review-window
policy, economic schema, own-time floor and stop/revoke semantics. No live
market action.

### Slice B — offline desk and ledger

Build a small local controller with deterministic fixtures. It should model
roles, obligations, opportunity cards, own-time blocks, budgets, proposals,
interventions and settlement records. Test restart, duplicate delivery,
uncertain outcomes, stop, pause and revocation.

### Slice C — clean-profile HeartBeat integration

Create the blank profile without copying API keys, logins or a model. Hermes documents that default-profile logins may still be readable by that profile for providers it has not signed into, so verify real auth resolution and do not promise credential isolation. Install and pin HeartBeat 2.0 only after review, and explicitly select minimal tool access. Set `agent_can_create` to `ask_first` or `no`, keep keep-warm off, set conservative turn limits, and verify which calls the plugin's priced-spend check does and does not count. Exercise a non-commercial role plus an own-time role. Verify Desktop behavior, restart recovery, inherited tool permissions and closed-window behavior. No external money, market outreach or command/URL watcher capability.

### Slice D — read-only market reconnaissance

Allow public read-only research through an explicit source/tool allowlist.
Measure whether the agent finds opportunities without the founder naming the
market or preferred business model. Record ordinary and unusual paths alike.

### Slice E — human-approved value tests

Permit exact-revision approval for bounded drafts, offers, coordination plans
or semi-physical experiments. Track founder labor and every external effect.
Start with reversible, low-cost tests and no automatic reinvestment.

### Slice F — review and selective capability expansion

Only evidence of useful behavior, accounting integrity, manageable
intervention rate and safe operation can justify a narrower or broader grant.
No automatic promotion, self-modification, replication or indefinite runtime.

## 8. Open decisions for implementation

- Which model/provider and credential arrangement belong to the clean profile?
- What is the first review-window length and protected own-time block size?
- Which public sources and tool capabilities are allowlisted for Slice D?
- Which accounting convention includes runtime cost and founder labor?
- What is the smallest reversible economic test for Slice E?
- Will long-running operation remain Desktop-local or use a separately
  approved gateway/host?
- What exact observatory view is required before any external action?

Until those decisions are approved, the repository describes a build
direction, not an operating authorization.

## 9. Runtime references reviewed

- [HeartBeat 2.0 v0.5.2 release](https://github.com/electricsheephq/heartbeat2/releases/tag/v0.5.2) and [version-pinned README](https://github.com/electricsheephq/heartbeat2/blob/v0.5.2/README.md) — reviewed scheduler behavior, cost semantics, normal-tool inheritance and settings. Re-check at implementation time.
- [Hermes profiles](https://hermes-agent.nousresearch.com/docs/user-guide/profiles) — profile state, credential behavior and `--no-credentials`; profile separation is not a host sandbox.
- [Hermes Desktop](https://hermes-agent.nousresearch.com/docs/user-guide/desktop) — Desktop/backend and closed-window behavior.
- Local environment inspected for this proposal: Hermes Agent v0.23.4; heartbeat2 is not yet installed or verified in the Archimedes profile.
