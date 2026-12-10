# 05 — Roadmap and developer handoff

## Current delivery

The repository is a design record, not a deployed agent. The immediate next
step after this proposal is founder review of `docs/07_LIVE_AGENT_DESIGN.md`
and the updated charter, governance and evaluation protocol. No live runtime,
commercial activity, profile, plugin, account or model schedule is authorized
by this roadmap.

## Slices

| Slice | Deliverable | Gate |
|---|---|---|
| 0 | Repository and design records | Founder review of design; no runtime action |
| A | Operating constitution, capability matrix, economic accounting and protected own-time policy | Resolve open design decisions |
| B | Small offline controller/desk with synthetic data, deterministic fixtures, opportunity cards, obligations, proposal outbox and audit | Acceptance tests in `docs/04_EXPERIMENT_PROTOCOL.md`; no external network/actions |
| C | Clean Hermes profile and HeartBeat 2.0 integration | Explicit model, config, plugin release, budget and Desktop behavior review; non-commercial test only |
| D | Read-only public market reconnaissance through a named source/tool allowlist | Evidence and cost review; no account, outreach or write capability |
| E | One bounded, reversible, human-approved value test; optionally named human/service coordination for a semi-physical step | Exact-revision approval, counterpart consent, costs/labor, acceptance and revocation checks |
| F | Review outcomes and selectively expand capabilities | Separate human approval for each capability; no automatic promotion |

Slices are intentionally gated. Completing a previous slice does not imply
approval to execute the next. Keep-warm remains off unless its cost path is
verified and separately approved. Do not deploy an always-on host as an
implicit consequence of using Hermes Desktop.

## Implementation guidance

- Keep Hermes and HeartBeat as replaceable runtime/scheduler adapters; keep
  the project controller, ledger, audit and capability gate conceptually
  separate from the chat transcript.
- Start with the smallest offline desk and synthetic records that test the
  lifecycle and accounting model. Avoid adding frameworks, vector databases,
  autonomous payments, background services or multiple agents until evidence
  requires them.
- Give Archimedes one clean profile. Do not clone personal memory or sessions.
  A profile isolates Hermes state, not host access or credentials; document
  what is actually shared by the selected provider and machine.
- Preserve raw evidence separately from model summaries and memory
  projections. Record provenance, uncertainty, actual model/tool usage,
  price/unknown-cost status, interventions and human labor.
- Require exact-revision approvals for external activity until a specific
  narrower capability is reviewed and granted. Fail closed on ambiguous
  outcome, approval, wake or settlement.
- Do not reward strange ideas merely for novelty or require an artifact from
  own time. Track whether opportunities are validated and whether own time is
  actually preserved.

## Proposed repo structure

```text
archimedes/
  README.md
  AGENTS.md
  PROJECT.json
  STATE.md
  docs/
    01_RESEARCH_CHARTER.md
    02_ARCHITECTURE.md
    03_GOVERNANCE_TREASURY.md
    04_EXPERIMENT_PROTOCOL.md
    05_ROADMAP.md
    06_DECISIONS.md
    07_LIVE_AGENT_DESIGN.md
  src/          # future offline controller only
  tests/        # future deterministic fixtures
  fixtures/     # synthetic data only
```

Do not put credentials, personal information, payment data, raw private chats
or sensitive experiment data in Git. License and software stack remain open
decisions. No cloud infrastructure, live market access, paid tests,
background schedule, account connection, real payment, public outreach,
physical action or capability expansion without separate approval.

## Developer handoff

For the next implementation session, start with `STATE.md`, then read
`docs/07_LIVE_AGENT_DESIGN.md`, `docs/01_RESEARCH_CHARTER.md`,
`docs/02_ARCHITECTURE.md`, `docs/03_GOVERNANCE_TREASURY.md` and
`docs/04_EXPERIMENT_PROTOCOL.md`. First return a concrete Slice A/B plan and
acceptance test inventory. Do not modify a live Hermes profile or enable
HeartBeat until the founder approves the exact model, profile setup, plugin
release, settings and cost boundaries.

## References

- [HeartBeat 2.0](https://github.com/electricsheephq/heartbeat2) — scheduling
  candidate; validate current release and Desktop behavior before integration.
- [Hermes Agent](https://github.com/NousResearch/hermes-agent) — candidate
  runtime and Desktop surface.
- [Hermes Profiles](https://hermes-agent.nousresearch.com/docs/user-guide/profiles)
  — per-profile state isolation; not a host sandbox.
- [Hermes Desktop](https://hermes-agent.nousresearch.com/docs/user-guide/desktop)
  — Desktop/runtime behavior and closed-window limitations.
- [Generative Agents](https://arxiv.org/abs/2304.03442) — prior work on
  externally stored experience, reflection and planning.
- [Anthropic Project Vend](https://www.anthropic.com/research/project-vend-1)
  — cautionary example of operational and economic-agent failures.

No experiment result, deployed service, validated business opportunity or
release is claimed by this roadmap.

## Distribution frontier — 2026-12-10

The local packaging slice now supersedes the documentation-only frontier for repository preparation. See [deployment](DEPLOYMENT.md), [capability coverage](CAPABILITY_MAP.md) and [verification](PACKAGING_VERIFICATION.md). Next operational testing remains a separate bounded clean-device/startup/workflow validation; packaging does not commission runtime or commercial work.
