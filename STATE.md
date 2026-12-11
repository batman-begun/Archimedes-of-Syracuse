# Archimedes of Syracuse — current handoff

## The Nairobi incident — documentation-only publication

The founder requested a single-commit public retrospective of the R-020 failure, named [The Nairobi incident](docs/incidents/THE_NAIROBI_INCIDENT.md). The account preserves history, actual progress, findings, consequences, the distinction between correction and delivery capability, and the next correct procedure. It was prepared on a clean checkout of `main` at `a6532d55600518fdc2c0e0854a6cbb654dbc2b14`, without importing the older dirty worktree.

Scope is the sanitized case, README navigation and this handoff only. Private source records were inspected; raw messages, addresses, account/transport identifiers, database rows and transcripts remain outside Git. The reviewed incident boundary was task v11/BLOCKED, three consumed invalid attempts and 0/3 valid CONTACTED; that historical snapshot is not live operating authority. Active-instance skill updates are described, not installed into the distribution by this change. No inbox read, buyer contact, remediation, Desk repair, runtime/goal/schedule change or release is part of this publication.

Local verification: `bootstrap.py verify` passed for all 190 payload files; the four offline suites passed under Python 3.14 (core 289, work 31, memory 25, awareness 3). An initial core run with the system Python 3.9 failed because it is below the documented minimum; no compatibility repair is included. Relative-link and scoped privacy-pattern checks passed. A separate source-grounded documentation review found no publication blockers; its nonblocking suggestion to clarify pre-send versus post-send checks was incorporated. Final staged diff/privacy and whitespace review precede publication; remote status is read from the publication commit/PR. These checks do not demonstrate behavioral improvement.

Next operational work, if separately authorized, must first reread current private state and resolve remediation/record-integrity dependencies. This publication does not resume it. Earlier distribution checkpoints below are retained as history, not instructions to replay a completed publication.

## Prior distribution checkpoint — retained

**Current frontier — 2026-12-10: clean distribution 0.1.0 proceeding to GitHub.** The founder requested the repository update after reviewing the preparation thread. Source candidate `a7bda82c417d951b99e6f9358439543b309d89f1` is on `build/clean-distribution`, based on `origin/main@eb69224f88ceefa915d0a9cfab247187832475a0`. A fresh fetch confirmed the baseline is unchanged, and all 347 offline tests plus the 190-file payload verification passed again before publication. The update uses a GitHub PR and remote CI. See [verification](docs/PACKAGING_VERIFICATION.md), [deployment](docs/DEPLOYMENT.md), [capability map](docs/CAPABILITY_MAP.md) and [source manifest](packaging/MANIFEST.json).

The source package includes reusable goal/task/job/tool/harness/memory/skill mechanisms and a clean profile, with pinned Hermes and HeartBeat dependencies. It excludes specific work, buyer/session/history/log/credential/grant/schedule state. Prior dirty/untracked device audit/brief/handoff artifacts were preserved outside Git before moving to the upstream baseline; only public distribution records are carried here. Earlier committed decisions are retained below and in docs/06_DECISIONS.md.

Fresh checks: 288 main offline tests, 31 work-store tests, 25 behavioral-memory tests and 3 in-memory awareness-protocol tests PASS. Complete scratch reconstruction from freshly fetched dependency commits produced 478 files and all 54 selected skills; install/doctor/update/rollback PASS, preserving synthetic user data/config. The manifest pins 190 authored payload files. Public candidate checks include relative paths, regular files, package/source hashes, profile links, syntax, retained license notices and absence of instance data. These are same-host offline results; clean-device viability, receiving-runtime model/child delivery, cross-OS, alternate runtime and measured efficacy remain NOT_RUN/UNKNOWN as specified in the verification record.

At the local packaging checkpoint, no GitHub push, merge or release had occurred. The subsequent founder request authorizes the source repository update; it does not commission a runtime study or a tagged release. No live profile/core/config change, model/connector/message, runtime activation or schedule/restart is part of this update. Detailed pre-change archive and command evidence are owner-private under the local Archimedes packaging evidence root; no private absolute paths or raw evidence are installed or published.

**Next step:** complete the GitHub source update through PR checks, preserving the offline-verification limits. A separately bounded clean-device startup/workflow study is the next operational acceptance step; source publication does not commission that runtime study. Remote CI results and integration status must be read from the GitHub PR rather than inferred from the local test results.

**PR #2 CI follow-up:** [source publication PR](https://github.com/batman-begun/Archimedes-of-Syracuse/pull/2) passed Python 3.14 but failed on Python 3.11.9 at `99b72a8`: the older standard-library email generator lost spaces when folding a long Unicode subject. The failure was reproduced locally with the runner's exact Python version. Outbound serialization now uses the 998-column header limit after encoding the body at its original 76-column base64 limit, and checks the serialized message against the approved intent before opening the adapter. Regression coverage checks exact subject/references/body recovery, line limits and rejection before adapter creation. All 348 offline tests pass on both Python 3.11.9 and 3.14.5; payload hashes and provenance were refreshed. Next: confirm replacement remote CI before integration. No live email or runtime was used.

**CI runner follow-up — 2026-12-11:** At `18307c0`, replacement macOS jobs were cancelled before acquiring a runner, including after a rerun. GitHub explicitly reported macOS arm64 capacity constraints for the Python 3.14 job; the Python 3.11 job has no test log or assigned runner. CI now selects `macos-15-intel` instead of `macos-latest`, retaining both Python versions and every offline check. This changes the CI host only; receiving-runtime validation and Intel compatibility remain unverified until evidence is available. Next: wait for fresh PR checks and integrate only after they pass.

## Historical repository handoff — retained from the upstream design proposal

The following dated proposal snapshot is historical; its documentation-only status does not describe the new source candidate above, and it does not grant runtime execution.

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
