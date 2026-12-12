# Clean deployment and operations

The product unit is a new Archimedes profile with reusable mechanisms and empty user stores. Working-agent migration is a separate private export/import workflow. Never copy an existing `.hermes` tree or live database into this repository.

For recovery when upstream is unavailable, the [P0 preservation artifact](PRESERVATION.md) restores the exact dependency Git snapshots and the macOS arm64 base Python environment offline. It is an owner-local artifact with a recorded digest, separate from the normal network-fetch flow below; optional tool/UI closures and clean-device runtime remain unverified.

## Prerequisites and reconstruction

Use macOS arm64 initially, a standard Python 3.11+ for bootstrap, Git, and Python 3.14 plus `uv` for the pinned Hermes host. Bootstrap uses only the Python standard library. File locking uses `fcntl`, so native Windows requires an adapter or a suitable POSIX environment; that target is unverified.

1. Clone/download this repo and select an immutable release/commit once one is published. Run `python3 bootstrap.py verify` to validate every payload hash.
2. Run `python3 bootstrap.py fetch-dependencies --destination /absolute/new/dependencies`. It fetches exact commits from `dependencies.lock.json`, checks HEAD and selected manifest/lock/license hashes, and does not install or start either dependency. The destination must be new for both checkouts. No model, account or service is contacted by these source downloads.
3. With `uv` available, provision the upstream dependency environment from its lock:

   ```sh
   uv sync --directory /absolute/new/dependencies/hermes-agent --frozen --python 3.14
   ```

   This is a user-run dependency installation step; it was not a clean-device runtime test performed by packaging. Follow the pinned Hermes README/installation documentation for OS prerequisites and optional tool dependencies. Do not substitute the latest Hermes release without a compatibility review.
4. Preview the file targets with `python3 bootstrap.py plan --home /absolute/new/profile --dependencies /absolute/new/dependencies`. Install with `python3 bootstrap.py install --home /absolute/new/profile --dependencies /absolute/new/dependencies`. The installer reads selected upstream files from exact Git objects, so uncommitted dependency edits are not imported. It copies the 38 inherited skills and HeartBeat implementation alongside the Archimedes payload. Custom skills keep their packaged overrides and licenses.
5. Run `python3 bootstrap.py doctor --home /absolute/new/profile`. It checks receipt-owned hashes and registered goal callbacks using an offline host-interface fixture. A PASS does not prove actual Hermes prompt delivery or model comprehension. Doctor reports whether dependencies were provisioned.

Omitting `--dependencies` creates a smaller Archimedes-only fixture install for offline evaluation; doctor marks dependencies unprovisioned. Use the complete dependency option for the documented new-device flow. No original profile or private cache is needed for subsequent goal callback checks; dependency checkouts remain necessary for running the host and for reproducible updates.

## Configuration and manual startup

The receiving `config.yaml` is JSON syntax accepted as YAML. It supplies no provider/model, connector account, token or schedule. It disables adopting external logins, HeartBeat, automatic plugin updates, background review and curator, and enables skill-write review. There are no cron definitions or imported grants.

Provision the operator's provider/model and credentials using the pinned Hermes onboarding. Read effective configuration after onboarding; shared OS credentials, inherited environment, global services and the host's provider behavior remain outside this package's containment. For the conventional named profile, install at `$HOME/.hermes/profiles/archimedes`, then use the host executable at `dependencies/hermes-agent/.venv/bin/hermes --profile archimedes`. Configure it before starting a chat. A custom profile location needs the host's supported profile-root routing; the offline `--home` flag does not register a Hermes alias or change its active profile.

Before the first model turn, approve one bounded workflow, provider/model, budget, tool access, expiry and stop path. Starting a chat, gateway, connector, keeper, model probe or scheduler is a manual operational gate. This package does not do so. Keep HeartBeat disabled until its context/resource/stop semantics are reviewed for that surface. No old permissions or budgets transfer to a new installation.

For runtime Deal Desk use, explicitly configure `ARCHIMEDES_PROFILE_HOME`, `ARCHIMEDES_EMAIL_ACCOUNT` and/or `ARCHIMEDES_COLONY_ACCOUNT` in the receiving environment after authorization. Adapters require the selected profile identity and matching thread/account scope. Code availability does not enroll a buyer or grant sending permission. The copied production wrapper is a mechanism template; a real native job needs a new deployment/grant and an exact installed wrapper binding. No job is supplied.

Installed core modules live under `PROFILE/lib`: use `PYTHONPATH="$HERMES_HOME/lib" python -m archimedes --help` or `python -m tools.deal_desk.cli --help` in an explicitly selected local environment. The controller's CLI uses synthetic model/tools; it is not an admission gate in front of every live Hermes request. Behavioral-memory and awareness helpers live under `PROFILE/mechanisms/`. Their live probes/keeper require independent authorization and are not called by bootstrap.

## Update ownership and rollback

Quiesce the target profile and external writers first. The installer lock serializes this bootstrap's operations; it is not a lock on Hermes or every writer. In-place updates of a running instance and crash/power-loss recovery during the directory-swap window remain unverified.

```sh
python3 bootstrap.py update --home /absolute/profile --dependencies /absolute/dependencies
python3 bootstrap.py doctor --home /absolute/profile
python3 bootstrap.py rollback --home /absolute/profile --id ROLLBACK_ID
```

Updates refuse changed package-owned files, symlinks or a new payload target colliding with user data. They preserve user configuration and unowned state. Updates of a dependency-provisioned installation require exact source checkouts again. A staged directory replacement keeps the old directory available until the new one is in place; there is a filesystem rename window, so this is not a power-loss transaction.

Each successful update returns a rollback ID and retains only the prior package-owned bytes/receipt under `.archimedes-backups/ID`; it does not create a new private user-data export. Rollback verifies every before-image and the immediate successor receipt before writing, preserves current user configuration/state and refuses package drift. Existing backup retention is operator-managed; never publish these receiving-profile stores. Native Hermes profile-distribution installation/update is separate and is not the installer exercised by this repository.

## Boundaries

The package excludes learned instances of memory/skills, sessions/chat history, task/job records, buyer data, queues, checkpoints, approvals/grants, schedule state, browser/auth state, logs, private evidence and backups. Source tests contain synthetic fixtures and reserved example identities. Copyright contacts inside preserved third-party license notices are attribution, not runtime account settings.

Bootstrap and receipt hashes establish byte identity relative to the downloaded source. They are not an independent signature or permission grant. A future public release should pin the reviewed Git commit/archive and record its digest. Fresh-device startup, representative workflow, failure/recovery and any cross-OS/non-Hermes target must be validated separately.
