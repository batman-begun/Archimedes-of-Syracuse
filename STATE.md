# Archimedes of Syracuse — current handoff

**Status:** Design proposal is packaged for founder review in [PR #1](https://github.com/batman-begun/Archimedes-of-Syracuse/pull/1) from branch `docs/hermes-native-agent-design`. No agent has been built, configured or deployed. No profile, HeartBeat plugin, external market access, commercial action, account, payment or background schedule has been enabled.

## Project intent

Archimedes has three accepted conceptual objectives: (1) discover and pursue legitimate livelihood opportunities, including digital, coordination and potentially semi-physical work; (2) maintain useful continuity between messages; and (3) preserve discretionary time for reflection, wandering, play and creation. The detailed capability matrix, protected own-time floor and operating plan are proposals for review, not operational authorization. See [live-agent design](docs/07_LIVE_AGENT_DESIGN.md), [charter](docs/01_RESEARCH_CHARTER.md) and [decision register](docs/06_DECISIONS.md).

USD 200 and fixed 20/30/50 allocation were dummy placeholders and are retired. No income target or optimal time ratio is configured. The proposed allocation is a protected own-time floor plus an adaptive pool; review window and floor size remain open.

## Next handoff

Start with this file, then read the live-agent design, charter, architecture, governance, protocol and roadmap. The next step is founder review of the design proposal and resolution of Slice A decisions. If approved, prepare a concrete offline Slice A/B plan and deterministic acceptance tests before implementation. Do not create or alter a Hermes profile, enable a plugin, connect credentials, schedule agent activity, access markets, contact counterparts or authorize spending without a separate explicit decision.

## Runtime notes

Hermes Desktop is the preferred initial human surface. A clean profile is the chosen context boundary, not a host/network sandbox. HeartBeat 2.0 is the preferred scheduling candidate; the reviewed reference was v0.5.2, but the installed plugin and target behavior have not been verified. The future profile should copy no credentials or model; default-profile logins may nevertheless remain readable, so verify provider-specific shared-auth behavior before setup. Desktop wakes may wait while the app is closed; 24/7 availability is not assumed. Keep-warm is off by default. Record actual versions, costs, calls, interventions and wake states in future work.

The founder's memory/context-compression, tool/MCP result-compression, Elephant–Goldfish memory and provider session continuity notes remain implementation questions, not approved requirements. Any provider cutoff or rollover behavior must be validated against a named provider/model/version before it influences the design.

## Source records and safeguards

Seven bootstrap Markdown records were retrieved from their Drive originals and compared with the OMNI/LUMOS archive. The source manifest, candidate checkpoint and archive routing are pinned to [3ebc0117](https://github.com/batman-begun/omni-lumos-db/tree/3ebc0117a5b04cfb12bf0ebc03c4acdc3f324617). G16 is staged with partial historical coverage. Keep credentials, raw private chats, payment data and sensitive logs outside Git.

## Verification

This PR changes documentation only. No application code exists, and no runtime or experiment has been executed. See [protocol](docs/04_EXPERIMENT_PROTOCOL.md) for proposed acceptance tests. Implementation, review, release and every capability-stage transition require their own human decision.
