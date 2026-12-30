# Harness / reboot reconciliation

*Baseline 2026-12-30. This documents live-vs-pinned reality and what was done, not a claim that a synthetic offline run is a full agent.*

## 1. Hermes pin vs live

| Item | Value | Notes |
|---|---|---|
| Live profile Hermes commit (at audit) | `d8778557` | observed at audit time |
| Pinned in `dependencies.lock.json` / `PRESERVATION_PROVENANCE.json` | `a428f5344f777ccafe389c79d5b09384abef1437` | the revision the package and P0 closure were built on |

**Decision:** keep the pin `a428f534` and document the live delta. The P0 archive and its artifact manifest were produced against that pin; changing the pin would require re-fetching/rebuilding the closure and re-verification, and would invalidate the recorded after-image. Updating the pin is a separate, approved rebuild task — not done here.

**What this means:** the package is reproducible at the pinned revision; the live profile is newer. A reboot from the package is not a claim to match live's exact revision. If live/newer features are required, that is a pin-update decision with its own verification.

## 2. Awareness keeper delta

| Item | Live | Repo |
|---|---|---|
| Path | `awareness/bin/keep_pilot_attached.py` | `mechanisms/awareness/keep_pilot_attached.py` |
| `websockets.connect` import | top-level (`from websockets.sync.client import connect`) | lazy, inside the connection block |
| Behavior | bounded local viewer; 3-day max; allowed tools; no prompts/wakes/rearm | same contract |

**Reconciliation:** no functional delta — only import placement. The repo version defers the import so importing the mechanism does not require `websockets` (offline-first). Strict parity would move the import to module scope; not done because it would make every import depend on the optional package. If parity is required, that is a one-line change with a test, not a behavior change.

The keeper is a viewer implementation, not a scheduler or a source of authority. It must not be used to rearm the stopped pilot.

## 3. P0 preservation artifact

- Original archive: `archimedes-p0-20261212-macos-arm64.tar.gz`, **198,035,411 bytes**, sha256 `100ddc09a5090537b9784eca86de5a27b9239f09273781fcf9171cdd4ca0b3d1`.
- At the owner location, only the `.sha256` was present; the tar was missing.
- Unpacked closure: `.../p0-20261212T020805+0700/artifact/` = **90 files**, ~197 MB; `acquisition` (718M), `drill` (2.5G) and `evidence` (208K) are separate retained inputs/evidence, not the portable package.
- **Created:** `/Users/batman/Archimedes-Preservation/archimedes-p0-20261230-portable.tar.gz` — 198,088,338 bytes, sha256 `5f9c17bf81900301f75cc3dfa9588c1706ef43b6d468c3794ece92c29d5e5b95`, 101 tar entries (90 files + directory entries). This is a **repack**, so its hash is not the original archive hash; `100ddc09…` remains the reference for the original bytes.
- Archive-only restore/build on macOS arm64 had passed before; this does not add clean-device, off-device, or full-agent claims.

**Blocker:** no founder-authorized off-device destination was supplied, so no off-device copy was created and no secret was exposed to create one. If a destination is authorized, the tar and its `.sha256` can be copied there and verified; that remains an explicit grant.

## 4. Recovery verification (isolated, no live services)

- `bootstrap.py verify` → `ok: true`, 192 payload files, version 0.3.0.
- Offline suites on Python 3.14 in isolation: core 289, work 31, memory 25, awareness 3 (348 total) — PASS.
- Full fresh-profile install was **not** completed: the pinned dependency closure is absent (`$HOME/.local/share/archimedes/dependencies` is empty/not present), and install was not attempted with network/access beyond what is documented. This is an environment gap, not a result that the install fails.
- No live service, schedule, model call, or external action was started for these checks.

**No-Hermes alternative — actual limits:** with Git + Python stdlib only, one can reconstruct the harness/mechanisms, run offline checks, and read self-knowledge/skills. Without a model and tools there is no live agent loop; without credentials/sessions/live state there is no private context. That is a rebuildable starting point, not a restored instance. The only path to a Hermes runtime is the pinned closure (or an equivalent authorized supply), which is not present in this environment.

## 5. What this does not claim

Not: clean-device boot, off-device durability, full agent equivalence, model/tool efficacy, memory fidelity, or restoration of private state. Those remain separate, separately tested claims.