# 05 — Roadmap and developer handoff

| Slice | Deliverable | Gate |
|---|---|---|
| 0 | Documentation and offline deterministic study design | Founder review; no runtime deployment |
| 1 | Local test harness: mock model, synthetic data, phase accounting, audit and manual stop | Tests in protocol pass; no live network or scheduling |
| 2 | Bounded one-model sandbox experiment | Separate approval of model, budget, duration, sources and access; safety review |
| 3 | Compare memory, observation and allocation conditions | Reproducible data and evaluator rubric |
| 4 | Review findings and possible further experiments | Human decision; no automatic expansion |

## Proposed repo structure
```text
archimedes/
  README.md
  docs/01_RESEARCH_CHARTER.md
  docs/02_ARCHITECTURE.md
  docs/03_GOVERNANCE_TREASURY.md
  docs/04_EXPERIMENT_PROTOCOL.md
  docs/05_ROADMAP.md
  docs/06_DECISIONS.md
  src/          # future offline prototype only
  tests/        # future deterministic fixtures
  fixtures/     # synthetic data only
```
Proposed repo name: `archimedes`, private by default pending owner choice; do not put OMNI credentials, personal information, payment data, logs or private source files in Git. No license decision yet. Start with documentation-only commit. Developer assignment: review docs, identify ambiguities, propose an offline Slice 1 test plan before writing any live integration. Do not create cloud infrastructure, schedule model execution, connect financial accounts, launch agents or change runtime policy. Any such scope change requires separate review.

## References / inspiration
- Octopus OS: https://github.com/miuuyy/Octopus-SI-OS ; reported experiment https://octopus-os.si/experiments/octopus-first-earnings/ (prior conversation; not independently audited in this document).
- Generative Agents: https://arxiv.org/abs/2304.03442 — inspiration for externally stored experience/reflection/planning.
- Hermes Agent: https://github.com/NousResearch/hermes-agent — candidate runtime, verify current installed version separately.
- Anthropic Project Vend: https://www.anthropic.com/research/project-vend-1 — economic feasibility caution.

No experimental result, deployed service or Git remote is claimed by this package.
