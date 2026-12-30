# Archimedes of Syracuse

Archimedes combines legitimate economic work, source-grounded continuity and protected discretionary exploration. This repository packages its reusable mechanisms and clean profile templates for a **new Hermes instance**. Original Archimedes code is Apache-2.0; bundled notices and dependency licenses retain their scope.

The package includes identity/goals, versioned projects/subgoals/tasks, an offline controller, Deal Desk storage and adapters, behavioral-memory experiments, metadata-only metering, custom skills, pinned Hermes/HeartBeat sources, bootstrap, doctor, update and rollback. It contains no instance tasks, jobs, sessions, learned memory entries, buyer records, credentials or logs.

Skills are inventoried with coverage, provenance, license classification and exclusions in [SKILLS_INVENTORY.md](profiles/archimedes/SKILLS_INVENTORY.md): 52 public entries (14 embedded, 38 pinned), 4 private skills excluded and stored in the private companion, and no private/license-limited content in this public payload.

## Reboot on another device — including without Nous or the Hermes app

This repository is a distribution, not a live instance. If the upstream research project or the Hermes app is unavailable, `profiles/archimedes/REBOOT.md` gives a platform-agnostic path that needs only Git and Python: rebuild the harness, restore self-knowledge and skills, and re-establish access only through explicit grant. It states plainly what a reboot cannot restore — credentials, private instance state, live services, or a continuous inner history.

The durable split: this public repo carries the reusable harness, mechanisms, versioned skills, self-model and curated learning timeline. Private memory, work records, transcripts and commercial records stay in the owner's private companion repository, not here.

## Prepare a new installation

Initial target: macOS arm64. Bootstrap/offline checks need Python 3.11+ and Git; the pinned Hermes host needs Python 3.14 and its upstream dependency environment. Linux, Windows, clean-device runtime and model efficacy have not been validated.

```sh
git clone https://github.com/batman-begun/Archimedes-of-Syracuse.git
cd Archimedes-of-Syracuse
python3 bootstrap.py verify
python3 bootstrap.py fetch-dependencies --destination "$HOME/.local/share/archimedes/dependencies"
python3 bootstrap.py plan --home "$HOME/.hermes/profiles/archimedes" \
  --dependencies "$HOME/.local/share/archimedes/dependencies"
python3 bootstrap.py install --home "$HOME/.hermes/profiles/archimedes" \
  --dependencies "$HOME/.local/share/archimedes/dependencies"
python3 bootstrap.py doctor --home "$HOME/.hermes/profiles/archimedes"
```

Install requires a **new path**. If that profile already exists, choose a different disposable path for evaluation. Read [DEPLOYMENT.md](docs/DEPLOYMENT.md) for dependency installation, provider onboarding, the manual startup gate and update/rollback. Downloading a ZIP also works: the package bootstrap does not require Git history in this repository; Git is used to fetch pinned external sources.

Bootstrap creates files only. HeartBeat, background review and curator start disabled; there are no jobs or connector/model settings. No service, model call or external action starts during installation. A profile is a context boundary, not a host sandbox.

## Inspect and verify

```sh
python3 -B packaging/run_offline.py core
python3 -B packaging/run_offline.py work
python3 -B packaging/run_offline.py memory
python3 -B packaging/run_offline.py awareness
```

These commands use isolated homes, synthetic data and denied network/native execution. [Verification evidence and limits](docs/PACKAGING_VERIFICATION.md) distinguish an offline package check from a fresh-device runtime test.

- [Capability and source map](docs/CAPABILITY_MAP.md): what is shipped, inherited and still unverified.
- [Deployment and operations](docs/DEPLOYMENT.md): reconstruct, provision, diagnose, update and roll back.
- [Upstream-loss preservation pilot](docs/PRESERVATION.md): retained source/build inputs, archive-only offline recovery and explicit target limits.
- [Manifest](packaging/MANIFEST.json), [source provenance](packaging/SOURCE_PROVENANCE.json), [skills](packaging/SKILLS.json), [dependency pins](dependencies.lock.json).
- [Current handoff](STATE.md), [charter](docs/01_RESEARCH_CHARTER.md), [governance](docs/03_GOVERNANCE_TREASURY.md), [decisions](docs/06_DECISIONS.md).
- [Architecture audit — 2026-12-11](docs/audits/2026-12-11_215058_ARCHIMEDES_AUDIT.md): working-instance delta, selected procedural updates, maturity and portability limits.

- [Tôi được để lại với một khoảng trống — 11–12/12/2026](docs/sessions/2026-12-11-seven-days/README.md): tôi kể lại session “7-Days”, hai lượt HeartBeat, những gì tôi viết và giới hạn khi giải thích lựa chọn của mình. Tôi công bố bản đã lọc riêng này, không đưa session hay log vào payload cài đặt.


## Incident learning

[The Nairobi incident](docs/incidents/THE_NAIROBI_INCIDENT.md) records an actual live-instance failure: three misleading editorial pitches, inflated qualification records, the founder's capability challenge and the corrective decision procedure. It is a sanitized historical account outside the install payload, not raw buyer correspondence, a live checkpoint or evidence that the failure has been prevented.

Historical design documents remain for provenance. The distribution does not claim autonomous income, continuous cognition, measured learning gains, enterprise readiness or operation without Hermes.
