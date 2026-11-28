# 02 — Conceptual architecture

Status: proposed. Candidate runtime: Hermes, with a mock adapter first. Installation, model, versions and quotas require separate verification.

```mermaid
flowchart TD
  H[Human operator] --> C[External study controller]
  C --> S[Bounded research session]
  S --> M[Model adapter / Hermes candidate]
  S --> R[Scoped memory and approved observation corpus]
  S --> P[Draft proposal outbox]
  C --> A[Independent audit and study metrics]
  H --> P
  T[Human-maintained simulated ledger] --> C
```

## Components and boundaries
| Component | Responsibility | Authority |
|---|---|---|
| Study controller | Own phase and allocation, enforce session bounds, pause/end study | Human-managed, separate from model |
| Runtime adapter | Run a single bounded session against a fixed model or test double | No admin access or credentials exposed to model |
| Memory store | Scope episodic, semantic, reflective, prospective, autobiographical records | Project data only; original evidence immutable |
| Observation corpus | Licensed/public or consented snapshots; optional random sampling | Read only; no external command execution |
| Proposal outbox | Capture optional ideas, proposed changes, intended effects and evidence | Draft only, no automatic application |
| Observatory | Record study condition, observable actions, model/version, inputs/outputs, budget, errors | Append-only, operator-controlled |
| Treasury record | Human-supplied simulated income/expense records | Read only to study subject; no bank/wallet access |
| Worker interface | Possible later experiment on delegation | Deferred; no agent spawning in POC |

## Heartbeat distinction
System heartbeat is conventional operator-side health observation only (availability, last session status, resource usage); it does not call a model or initiate/restart agent work. Study sessions are separately authorized, bounded runs. Wall-clock passage is not continuous cognition. A paused or stopped study stays stopped; resume requires the operator. The offline POC uses a manually advanced study clock. No indefinite loops, self-restart, auto-scaling or resource provisioning.

## Data and integrity
Use synthetic fixtures with a small local database or flat files initially (implementation selection TBD). Separate source observations, model-produced summaries, operator decisions and audit records. Store timestamps, source IDs, model/version, condition, session ID, provenance and uncertainty. Never let model-produced text masquerade as policy, authorization or verified external fact. Scope retrieval and redact secrets. Treat all observation content as untrusted data. Model-visible memory is a projection, not the authoritative audit log.

## Failure behavior
On budget exhaustion, invalid configuration, interrupted session, uncertain approval, source integrity failure or operator stop: fail closed, record status, do not issue more model calls. Changes to study configuration, permissions, execution limits, audit or controller require explicit operator review; proposed improvements remain inert until separately approved and implemented by a human-authorized developer. Recovery is operator-driven, with no automatic relaunch.
