# Packaging verification — 2026-12-10

**Result:** locally reviewable clean-distribution candidate, version 0.1.0. The missing-payload gate from the repository audit is resolved for source packaging and same-host offline reconstruction. This is sufficient to review/publish a source candidate with the limits below; it is not a claim of clean-device operational viability.

## Baseline and scope

Prepared on `build/clean-distribution` from `origin/main@eb69224f88ceefa915d0a9cfab247187832475a0`. The previous checkout was four commits behind upstream. Its modified handoff/entrypoint and untracked device audits/briefs were preserved in an owner-private local archive before reconciling the public tree. Prior committed decisions remain in Git and the decision register; private operational/audit history is not installed into a new instance.

The owner authorized local implementation, packaging and offline checks, confirmed public GitHub visibility and selected Apache-2.0 for Archimedes-owned code. No live profile/core/config was edited; no host installation, model invocation, connector, message, schedule, restart or runtime activation was performed. External operations were public dependency-source retrieval only. No GitHub push, merge or release was performed.

## Fresh verification

| Check | Result | Evidence and limits |
|---|---|---|
| Main offline suites | PASS — 288 tests | Controller, goal context, Deal Desk/data/effects with injected transports, distribution install/update/rollback, meter relocation/privacy; no network or native program execution |
| Versioned work store | PASS — 31 tests | Separate scratch HOME/HERMES_HOME; graph/version/lifecycle/structural package checks |
| Behavioral memory | PASS — 25 tests | Synthetic heuristic/evaluation/rollback/transport-boundary fixtures; no live model |
| Awareness protocol | PASS — 3 tests | In-memory socket protocol fixture, finite expiry and terminal-state preservation; no actual gateway/WebSocket runtime |
| Authored payload inventory | PASS — 190 files | Source/destination allowlist, normalized relative paths, SHA-256, regular files, ownership and instance-state exclusions |
| Dependency provenance | PASS | Both exact commits fetched from their public repositories; selected upstream lock/license/manifest hashes match `dependencies.lock.json` |
| Complete clean profile | PASS — 478 files / 54 skills | New disposable profile built from this repo and fresh dependency Git objects: 16 custom skill trees + 38 inherited Hermes trees; HeartBeat source is included but disabled |
| Complete update/rollback | PASS | Same-host disposable profile; synthetic private work marker and operator config preserved; three goal callbacks and owned hashes pass after rollback |
| Original-root independence | PASS within offline scope | Relocated download used as install input; its source removed before installed goal checks. Complete dependency install reads fresh fetched Git objects, not the source device's live profile/workspace |
| Public payload checks | PASS within candidate scope | No instance DBs/logs/transcripts/grants/task/job data, machine-specific source path or symlink; licenses and copyright attribution retained; candidate syntax, internal profile links, provenance and whitespace checked |
| Native Hermes profile distribution | NOT_RUN | This repository uses its own stdlib bootstrap; do not borrow historical native installer receipts |
| Clean physical device / receiving-host startup | NOT_RUN | No provider onboarding, runtime/child prompt delivery or representative workflow run |
| Other OS/CPU or non-Hermes runtime | NOT_RUN | `fcntl`, host API and adapter dependencies remain explicitly documented |
| Learning quality / economic efficacy | UNKNOWN | Passing fixtures, historical mutations and source completeness are not held-out workflow gains or income |
| Remote CI | NOT_RUN | Workflow is included; it runs only after a future push/PR |

Detailed command logs, archived pre-change files and the fetched dependency checkouts are owner-private. Only aggregate reproducibility evidence is recorded here. Checks use independent scratch roots on the same machine; they are not OS sandbox or clean-device evidence.

## Reproduce locally

```sh
python3 bootstrap.py verify
python3 -B packaging/run_offline.py core
python3 -B packaging/run_offline.py work
python3 -B packaging/run_offline.py memory
python3 -B packaging/run_offline.py awareness
git diff --check
```

The test runner sets isolated homes and temporary storage, denies sockets and shell/native executables, and permits Python fixture subprocesses. The model transports and connector handles used by tests are synthetic. To reproduce the complete dependency path, follow `DEPLOYMENT.md` using a new destination; then verify the installed skill count and run doctor/update/rollback before manually commissioning runtime.

## Remaining operational acceptance

The smallest next runtime study is one separately approved clean-device macOS installation: provision the pinned host and the operator's provider, verify exact fresh parent/child goal context, run one bounded representative workflow and stop/recovery case, then record actual results, usage and limitations. It must not import historical tasks, schedules, credentials or grants. Public source publication can accurately label this candidate as offline-verified with clean-device viability NOT_RUN.

## Source publication follow-up — 2026-12-10

The founder subsequently requested the GitHub repository update. Before publication, a fresh fetch confirmed `origin/main` remained at `eb69224f88ceefa915d0a9cfab247187832475a0`; the clean source candidate was `a7bda82c417d951b99e6f9358439543b309d89f1`. Payload verification passed for all 190 files, and all four offline suites passed again (288 + 31 + 25 + 3 = 347 tests), with `git diff --check` clean. This recheck did not repeat the earlier dependency reconstruction or run a live profile. The table above records the local packaging checkpoint; remote CI and integration results belong to the publication PR.

### PR #2 Python compatibility correction

Initial CI at `99b72a8` passed Python 3.14 and failed Python 3.11.9 on the long Unicode email round-trip fixture. The failure reproduced on an isolated local Python 3.11.9: folding the subject at 78 columns lost spaces. The correction applies the 998-column RFC 5322 header limit after base64 body encoding, preserving the body's 76-column MIME lines, and verifies serialized content before adapter creation. The expanded fixture asserts exact subject, references and body plus both line limits; a new test checks that serialization mismatches prevent adapter creation and sending.

All four offline suites pass locally on Python 3.11.9 and Python 3.14.5 after this correction: 289 core + 31 work + 25 memory + 3 awareness = 348 per interpreter. The manifest still contains 190 payload files, with the outbound module's hash and source provenance updated. Replacement remote CI must confirm this correction in [PR #2](https://github.com/batman-begun/Archimedes-of-Syracuse/pull/2). These remain offline fixture checks, not live email or receiving-runtime validation.

### CI runner availability — 2026-12-11

At `18307c0`, replacement jobs on `macos-latest` were cancelled before test execution, including after a rerun. GitHub reported that the Python 3.14 job could not acquire a hosted runner and warned of macOS arm64 capacity constraints; the cancelled Python 3.11 job had no assigned runner or test log. The workflow now pins `macos-15-intel`, retaining the Python 3.11/3.14 matrix and all verification commands. This is a CI scheduling adjustment, not a passing test result or a receiving-runtime portability claim. Fresh results remain tracked in PR #2.

## Audit and selected procedure sync — 2026-12-11

Fresh local checks of the selected procedure/knowledge delta passed on macOS arm64 with Python 3.14.5: 289 core, 31 work, 25 memory and 3 awareness tests (348 total). The tested source was copied from an explicit tracked-file list plus the three selected new payload files into a private scratch root; unrelated untracked duplicate files were excluded. All suite homes/temp stores were isolated and network/native execution denied by the inspected runner. Existing fixtures cover package install/update/rollback and synthetic user-state preservation; no live profile was installed or updated.

Manifest verification passes for 193 authored files, up from 190 through two empty economics knowledge templates and one generic skill reference. Selected procedural source hashes and packaged adaptations are recorded in `packaging/SOURCE_PROVENANCE.json`; inherited skill selection, dependency pins and licenses are retained. The 348 passes verify existing mechanisms, not comprehension of the new prose, behavioral transfer or prevention of misleading offers. Python 3.11 was not rerun for this prose/data-only delta; its earlier receipt remains historical.

Read-only profile checks independently verified all three goal pins and default callback/export equality, including reads with the original source roots denied. These are host-interface checks, not fresh parent/child model delivery. Nine selected configuration/goal/lifecycle/scheduler files retained their hashes. Detailed private evidence and limits are recorded by the [audit](audits/2026-12-11_215058_ARCHIMEDES_AUDIT.md); clean-device, alternate OS/runtime, model, connector and runtime activation remain NOT_RUN in this round.
