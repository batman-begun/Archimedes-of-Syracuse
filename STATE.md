# Archimedes of Syracuse — current handoff

**Slice 0 · Documentation.** Founder approved the research direction and repository bootstrap. The next gate is review of a deterministic offline experiment plan. The founder owns approval. Model/version, prepaid budget, run duration, rubric and sample size remain open.

## Context

The study asks whether a single longitudinal AI subject develops sustained research interests when given bounded discretionary time. See the [charter](docs/01_RESEARCH_CHARTER.md), [decisions](docs/06_DECISIONS.md) and [roadmap](docs/05_ROADMAP.md).

Design follow-ups from chat include context compression, tool/MCP result compression, Elephant–Goldfish memory and provider session continuity. The observed provider cutoff of approximately 100 requests and candidate rollover at 98–99 are provider-specific hypotheses for validation. A simulated rollover should preserve completed work, pending approvals, budget and open decisions across retries. Hermes remains a candidate adapter. The external controller owns the study clock, heartbeat and stop authority.

Treasury is simulated in Slice 1. For any later separately approved receive-only study, the founder's boundary is a fixed public receiving address and human confirmation of receipts. Wallet access and payments require capabilities outside the subject.

## Artifacts and provenance

Seven bootstrap Markdown records were retrieved from their Drive originals and compared with the OMNI/LUMOS archive. The source manifest, candidate checkpoint and archive routing are pinned to [3ebc0117](https://github.com/batman-begun/omni-lumos-db/tree/3ebc0117a5b04cfb12bf0ebc03c4acdc3f324617). G16 is staged with partial historical coverage. Chat retrieval was targeted. This repo is the operating record for future build work.

## Software controls

- Contract and acceptance live in the [protocol](docs/04_EXPERIMENT_PROTOCOL.md). Trust boundaries and external control live in [architecture](docs/02_ARCHITECTURE.md) and [governance](docs/03_GOVERNANCE_TREASURY.md).
- Slice 1 entry criteria require a reproducible local setup, deterministic fixtures, synthetic data, no external network, explicit stop behavior and reviewed limits.
- Build commands, dependencies, source layout and CI await an implementation. No runtime, production target or release controls are configured. Preserve Git history and assess local restoration from a checkpoint before a live study.

## Software verification

Use the [protocol](docs/04_EXPERIMENT_PROTOCOL.md) to check accounting, stopping, restart and failure cases. Runtime verification is NOT_RUN. Review and release require separate founder approval.
