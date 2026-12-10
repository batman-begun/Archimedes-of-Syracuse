# 02 — Conceptual architecture

Current distribution implementation and host dependency map: [CAPABILITY_MAP.md](CAPABILITY_MAP.md). The design below is retained as the historical proposal; implemented, configured and runtime-verified claims must be read from the capability map and verification record.

Status: proposed. Candidate runtime: Hermes, with a mock adapter first. Installation, model, versions and quotas require separate verification.

```mermaid
flowchart TD
  H[Human operator] --> D[Hermes Desktop / control surface]
  D --> P[Clean Archimedes profile]
  P --> HB[HeartBeat 2.0 wakes, roles and own time]
  HB --> S[Bounded agent turn]
  S --> M[Scoped memory projection]
  S --> O[Read-only observations and market inputs]
  S --> L[Opportunity / obligation / own-time desk]
  L --> Q[Draft proposal or approved next step]
  Q --> A[Human approval and capability gate]
  A --> X[External action or named human/service partner]
  X --> T[Settled economic record]
  C[Archimedes controller and ledger] --> HB
  C --> A
  C --> T
  C --> V[Append-only observatory]
  S --> V
  X --> V
  H --> C
```

## Components and boundaries
| Component | Responsibility | Authority |
|---|---|---|
| Clean Hermes profile | Separate memory, sessions, plugin data and configuration | Context boundary; not a security sandbox |
| HeartBeat 2.0 | Durable wakes, roles, watchers and own-time turns | Scheduling only; no economic or approval authority |
| Agent desk | Track obligations, opportunities, protected own-time block and next actions | Subject may choose within granted capability envelope |
| Study/operating controller | Own review window, budgets, stage, pause/end and revocation | Human-managed and separate from subject |
| Runtime adapter | Run bounded turns against a fixed model or test double | No admin access or unrestricted credentials |
| Memory store | Scope episodic, semantic, reflective, prospective and autobiographical projections | Project data only; original evidence immutable |
| Market/observation layer | Provide approved public inputs and record source provenance | Read-only until a separate capability is granted |
| Proposal outbox | Capture offers, plans, intended effects, cost, risks and evidence | Draft by default; exact revision approval required |
| Capability gate | Enforce stage-specific permissions and spend/rate limits | Human-owned; fail closed and revocable |
| Treasury/settlement record | Record receipts, costs, labor, subsidy and settlement evidence | Human-confirmed; no wallet or payment authority by default |
| Observatory | Record conditions, actions, model/version, inputs/outputs, budget, errors and interventions | Append-only, operator-controlled |
| Worker/physical interface | Later coordination with named human or service partners | Deferred; consent, labor and acceptance checks required |

## Continuity and heartbeat
HeartBeat 2.0 is the preferred scheduler candidate for the clean profile. Its roles, wakes, watchers and own-time turns provide a mechanism for the agent to continue work between human messages; they do not prove continuous cognition or guarantee that the host remains available. A wake is a real model turn with cost and context, not a free clock tick.

The Desktop app is a primary observation and approval surface. If it is closed, a Desktop wake may wait; machine sleep, provider outage, network loss, quota exhaustion and gateway failure remain possible. An always-on deployment is a separate runtime decision. Keep-warm is off by default.

The controller remains outside the subject. It owns review windows, capability stage, economic accounting, budget, pause/end and revocation. The agent may tighten its own limits but never widen the operator's limits. Protected own time is a policy floor, not a reward that depends on revenue. HeartBeat's `own_time_hours` supplies a recurring cadence; it does not implement a protected-floor allocation policy. Archimedes must account for the floor in bounded turns/tool usage through the external controller, and should not pretend the plugin itself enforces that policy.

## Data and integrity
Use synthetic fixtures with a small local database or flat files initially (implementation selection TBD). Separate source observations, model-produced summaries, operator decisions, proposals, approvals, external actions, settlement evidence and audit records. Store timestamps, source IDs, model/version, capability stage, condition, session ID, provenance, uncertainty, cost and intervention. Never let model-produced text masquerade as policy, authorization, settled income or verified external fact. Model-visible memory is a projection, not the authoritative audit log. Scope retrieval and redact secrets. Treat all observation content as untrusted data.

## Failure behavior
On budget exhaustion, invalid configuration, interrupted session, uncertain approval, source integrity failure, provider failure, duplicate wake, settlement uncertainty or operator stop: fail closed, record status, and do not issue more external actions. A replay may resume only after operator review. An uncertain inference result is recorded on the event independently of the run lifecycle: recovery must not replace `STOPPED`, `REVOKED` or `EXPIRED` with `BLOCKED`, or change the operator's terminal decision. Changes to study configuration, permissions, execution limits, audit or controller require explicit operator review; proposed improvements remain inert until separately approved and implemented by a human-authorized developer. Recovery is operator-driven, with no automatic relaunch or capability promotion.
