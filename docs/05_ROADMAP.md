# 05 — Roadmap and developer handoff

## Current delivery

The reviewed design remains in [PR #1](https://github.com/batman-begun/Archimedes-of-Syracuse/pull/1). The founder-provided kickoff authorizes a local offline Slice A/B prototype in a separate worktree based on reviewed head `24c04ef55e85f30948c075115ea5af497395d634`; this does not modify or merge PR #1. The active worktree is `kickoff/archimedes-p0`. No live model/profile/plugin, external market access, credentials or real-world effect is authorized.

## Slices

| Slice | Deliverable | Gate |
|---|---|---|
| 0 | Repository and design records | Founder review of design; no runtime action |
| A | Operating constitution, capability matrix, economic accounting and protected own-time policy | Resolve open design decisions |
| B | Small offline controller/desk with synthetic data, deterministic fixtures, opportunity cards, obligations, proposal outbox and audit | Acceptance tests in `docs/04_EXPERIMENT_PROTOCOL.md`; no external network/actions |
| B | Offline deterministic controller with SQLite, fake clock, test-double cognition and fixture-only tool | Full A/B acceptance suite; no network, credentials, live Hermes, HeartBeat or real effects |
| C | Clean Hermes profile + selected model/endpoint; operator-triggered/manual inference baseline | Separate founder gate after auth, toolset, request cap, cost and recovery semantics verified |
| C2 | Optional HeartBeat scheduler experiment | Only if wake admission demonstrably precedes inference; otherwise remain manual |
| D | Public read-only market reconnaissance | Named source/tool allowlist, safety and cost review |
| E | Human-approved, bounded external value test; optionally named human/service partner | Exact-revision approval, counterpart consent, labour/cost/safety/acceptance checks |
| F | Review outcomes and selectively expand capabilities | Separate explicit approval; never automatic promotion |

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
- Keep inference admission ahead of any model transport and keep tool/effect
  admission separate. A HeartBeat wake that enters Hermes before the controller
  is not safe to enable merely because messages are muted or delayed.
- Use deterministic receipts and a verifier outside the model. A checkpoint
  or model completion claim is not proof of an external effect.
- Persist intent before effects; on recovery reconcile durable receipts. An
  unknown result blocks rather than retrying automatically.
- Reserve own-time request/tool capacity before assigning flexible work.
  HeartBeat's own-time cadence alone does not enforce an Archimedes reservation.
- Compare Hermes native session resume with controller/checkpoint before
  keeping duplicate continuity logic. Keep scheduler effects out of that arm.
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

Slice A/B offline prototype is implemented in `archimedes/` with acceptance tests in `tests/`. From the worktree root:

```sh
python3 -m unittest discover -s tests -v
python3 -m archimedes demo --db "$HOME/.hermes/cache/scratch/archimedes-demo/runtime.sqlite3" --fixture-dir "$HOME/.hermes/cache/scratch/archimedes-demo/fixtures" --run-id demo-001
```

The demo uses only deterministic synthetic fixtures; do not treat it as evidence of livelihood, memory quality, or subjective experience. Runtime database and fixture artifacts should remain outside Git. Before Slice C, obtain separate founder approval for the exact profile/auth resolution, model/endpoint, toolset, request/cost budget, HeartBeat release/settings and recovery/stop behavior. Keep wake manual unless pre-inference controller admission is proven.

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
