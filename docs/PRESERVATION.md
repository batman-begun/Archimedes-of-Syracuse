# Source and build-input preservation — P0 pilot

**2026-12-12: PASS for the pinned source snapshots and the macOS arm64 base Python environment.** The dependency archive was restored and rebuilt with all network denied by macOS, original source/profile/cache roots unreadable, and the primary artifact directory also unreadable. No Hermes app entrypoint, model, gateway, connector or scheduler was started. This proves the scoped upstream-loss recovery path; it does not prove an independent Archimedes runtime or clean-device boot.

The founder commissioned this pilot after the [Architectural Distillation & Independence proposal](audits/2026-12-12_015310_ARCHIMEDES_AUDIT.md). Baseline: `audit/architecture-2026-12-11@af12a91ff9faba644d8ad7ef6e29d54d3abd6339`, with the preceding proposal/STATE edits present and 45 unrelated untracked duplicate files preserved. No commit, publication or runtime change is part of this pilot.

## Retained artifact

The portable file is `archimedes-p0-20261212-macos-arm64.tar.gz`, **198,035,411 bytes**. The owner-local archive is under `$HOME/Archimedes-Preservation/`; the unpacked primary is under `$HOME/.local/share/archimedes-preservation/p0-20261212T020805+0700/artifact/`. Both are on the same physical host. No external mirror/off-device copy or disaster-recovery durability is claimed.

| Identity | SHA-256 |
|---|---|
| Archive | `100ddc09a5090537b9784eca86de5a27b9239f09273781fcf9171cdd4ca0b3d1` |
| `PRESERVATION.json` | `2c8c66ffc9e2d8071854a110c04c6abf0a7fa539e51dfe45920d28eab1198c71` |

The separately retained [sanitized provenance](../packaging/PRESERVATION_PROVENANCE.json) records source/object counts, tool hashes, verification, exclusions and failures. These digests establish identity relative to this checkpoint; they are not independent signatures. The large dependency archive stays outside Git. Public redistribution was not performed.

| Input | Retained coverage |
|---|---|
| Hermes `a428f5344f777ccafe389c79d5b09384abef1437` | Exact commit + complete tree: **27,866 files / 28,712 Git objects**, including code, tests, docs, manifests and notices |
| HeartBeat `0203250ece2a9c6e0ce0a7cbd5a4448f29800a49` | Exact commit + complete tree: **267 files / 286 Git objects** |
| Git closure | Explicit one-commit shallow snapshot; authentic commit object retained, ancestors excluded; no external alternates, remotes, filters, hooks, config or working edits |
| External Git payloads | No gitlinks/submodules or unresolved LFS pointers in either inspected pinned tree; capture fails if encountered |
| Python | CPython **3.14.9**, Darwin arm64 standalone archive; bytes match the pinned Hermes `pm/lock.json` digest |
| Build/install tool | `uv` **0.13.5**, Darwin arm64 archive; matches the same upstream tool lock |
| Runtime Python graph | **65 target wheels**, hashes matched to upstream `uv.lock`; frozen base graph exported and retained |
| Editable-build inputs | `setuptools==84.1.0` and `wheel==0.48.0`, plus runtime `packaging==26.3`; **67 wheels total** |
| Restoration tools | Standalone source restore and environment restore scripts; 90 regular artifact files including manifest, inventory, README and notices |

This is a binary build-input closure for the selected Python environment, not a from-source rebuild of CPython, `uv` or native wheels. System macOS libraries and Git remain prerequisites. A host Python 3.14 is used for initial verification/extraction; the retained interpreter performs the environment build. Archimedes-owned source and its 193-file profile payload remain in this repository and are not duplicated into the dependency archive.

## Reproduce restoration

After checking the archive digest against the separate record, extract it into a new scratch directory using Python's safe tar extraction or an equivalent trusted extractor. It contains an `archimedes-p0/` folder. Run from a directory outside the original source/profile roots:

```sh
python3 -B /absolute/archimedes-p0/restore_preservation.py verify \
  --artifact /absolute/archimedes-p0
python3 -B /absolute/archimedes-p0/restore_preservation.py restore \
  --artifact /absolute/archimedes-p0 \
  --destination /absolute/new/recovery
```

Destination must be new. The verifier checks every retained file before destination writes, then the restore checks exact Git trees, bytes, executable bits and symlink targets; `git fsck --full` runs on both snapshots. Fresh HOME, temporary storage and UV cache are selected; the inherited environment is excluded. The restored source roots have no remote or alternate object store.

The environment restoration performs: extract retained Python/uv; export the frozen base graph from the restored lock; compare the export's hash with the retained export; create a new venv; install exact hashed runtime wheels with `--no-deps --offline --no-index`; install build requirements; build the source in editable mode without build isolation; check dependencies; import selected Python/native modules and compare installed versions. This follows the upstream source-install model. It does not override the upstream wheel/sdist build guard.

The resulting `RESTORE_RECEIPT.json` records command arguments, exit status, durations and output hashes. `logs/` retains outputs. A build PASS without an OS guard is not proof that network/original roots were inaccessible.

For the pilot, `/usr/bin/sandbox-exec` applied `(deny network*)` to the launcher and descendants, denied reads from the original `.hermes`, repository, acquisition, cache and primary artifact roots, and denied writes to the primary artifact/profile/repository. The launcher extracted only the separately held archive. A real IP socket failed with `PermissionError`; reads of a known public source file and a synthetic acquisition file also failed with `PermissionError`. Those canaries are tested before source restore. `--assert-denied-read /absolute/known/file` repeats these assertions under a receiving OS guard. An offline installer flag alone cannot establish that isolation.

## Capture source snapshots again

The [source tool](../packaging/preserve_sources.py) reads exact Git objects, never working-tree bytes. Supply only checkouts containing the two [locked commits](../dependencies.lock.json):

```sh
python3 -B packaging/preserve_sources.py capture \
  --lock dependencies.lock.json \
  --source hermes-agent=/absolute/source/hermes-agent \
  --source heartbeat2=/absolute/source/heartbeat2 \
  --destination /absolute/new/source-artifact
python3 -B /absolute/new/source-artifact/preserve_sources.py restore \
  --artifact /absolute/new/source-artifact \
  --destination /absolute/new/restored-dependencies
```

The source manifest describes the deliberate shallow boundary. The pack is a self-contained Git pack of the exact commit/tree objects, rather than a potentially prerequisite-dependent incremental bundle. Existing source checkouts are read only. The tool checks lock-pinned license/manifest bytes before capture and refuses unresolved LFS/submodules instead of producing a false completeness claim.

For a fresh build-input acquisition, read `pm/lock.json` from the retained Hermes tree for the exact target toolchain URL/digest. Keep the archives intact and verify their digests before extracting. Use the retained `uv export --frozen --no-default-groups --no-emit-project --no-header` on the source lock. Download only target binary wheels with hashes required and dependency re-resolution disabled; retain the exact build requirements from `pyproject.toml`. `WHEELS.json` maps filename/bytes back to upstream lock URLs/hashes and embeds notice inventories; `BUILD_INPUTS.json` names the chosen scope. Re-seal all new inputs in a new `PRESERVATION.json` and repeat the guarded archive drill before declaring the artifact verified. Changing the platform/extra/version is a new preservation target, not an implicit extension of this receipt.

## Verification and failures retained

| Check | Fresh result / limits |
|---|---|
| Restore exact source, no original stores | **PASS**: both Git fsck checks, file/mode/target inventories, no remotes/alternates |
| Archive-only OS-guarded restore/build | **PASS**: 65 runtime wheels, 2 build wheels; 68 installed distributions including editable Hermes; Python/native imports pass |
| Dependency check | Raw `uv pip check` exits 1 for one known upstream override: `browser-harness` requires Pillow 12.3.0, upstream lock deliberately chooses 13.0.0. Retained upstream `pm/pip_check.py` accepts exactly that recorded override; unexpected conflicts fail |
| Artifact corruption | **PASS**: changed byte in `nemo-relay` wheel rejected before destination exists |
| Synthetic preservation acceptance | **PASS — 6 tests**: exact LF bytes/modes/symlinks after source loss; parent history absent; corrupt pack rejection; existing target preservation; incomplete LFS/submodule rejection; corrupt helper checked before import |
| Existing bootstrap against restored dependencies | **PASS**: install/doctor/update/rollback; **481 profile files**, synthetic user config/state preserved; offline callback fixture only |
| Existing authored payload verification | **PASS — 193 files**; preservation tools are separate distribution tooling and do not change the installed profile payload/manifest |
| Full core/work/memory/awareness suites | **NOT_RUN** in this pilot; profile/runtime code unchanged; focused new tests and existing distribution workflow exercised |
| Clean device, alternate OS/CPU, host/model/child delivery | **NOT_RUN** |
| Off-device backup / public release | **NOT_RUN** |

Initial failures are retained in owner-private evidence: public fetch was interrupted while checkout stalled; capture instead used exact local pinned Git objects. The first restore caught `.gitattributes` converting `activate.ps1` to CRLF; source restoration now materializes canonical blobs without checkout filters/EOL conversion. The first environment build found that `uv sync --frozen` follows lockfile URL sources despite `--find-links`; restoration now verifies the frozen export then installs exact local wheels. Initial synthetic fixtures used macOS's symlinked temporary root and were corrected to resolve it. None of these failures was converted into an unqualified PASS.

## Licenses, remaining inputs and next step

Archimedes's new tooling is Apache-2.0. Hermes MIT, HeartBeat Apache-2.0, Python/toolchain and wheel notices remain intact. Supplemental license sources are recorded. **`fetch-use` 0.4.0's wheel and exact sdist contain no LICENSE/NOTICE; publisher metadata declares MIT.** That metadata and the gap are retained; no copyright text is invented. Review that gap before redistribution.

This archive excludes Desktop/web/TUI/Node package closures, optional provider/MCP/connector extras, browser/native tool downloads, Nix/container images, model weights/credentials, other OS/CPU artifacts and ancestor Git history. Their manifests and source are retained where present, but that is not a verified build closure. No claim of full Hermes operation, all optional skills functioning, learned-agent migration, architectural independence or economic efficacy follows from this pilot.

Detailed evidence: `$HOME/.local/share/archimedes-preservation/p0-20261212T020805+0700/evidence/` and `drill/`. **P0 has a verified local recovery artifact for its declared target; whole-device loss remains uncovered.** Keep an owner-selected off-device copy with its independent digest/restore receipt as the next retention action. The next architecture R&D slice is P1: map mechanisms/coupling and freeze contracts for the first independent vertical slice. That extraction is not performed by this preservation pilot.
