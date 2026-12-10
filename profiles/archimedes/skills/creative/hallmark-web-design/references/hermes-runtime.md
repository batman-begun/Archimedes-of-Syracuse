# Hermes installation boundary

- Install this adapter only into the active Hermes profile. Its presence does not establish full-upstream source availability, theme previews, SlopLint execution, browser QA, or renderer readiness.
- Do not invoke `bootstrap-full-hallmark.sh` or its `install-upstream.sh` wrapper merely to verify skill installation. The bootstrap performs a network clone and defaults to writing `$HOME/src/hallmark-upstream` and `$HOME/.config/opencode/skills/hallmark`, outside the active Hermes profile.
- For a separately authorized full-source operation, explicitly select profile-scoped source/target paths, inspect the script and pinned source, preserve existing targets, and validate the result. Do not treat an installation grant for Hermes as permission to modify OpenCode or another agent/profile.
- The parity script checks counts, filenames and aggregate size; it is not per-file cryptographic verification, a security review, or browser/functional QA. An existing clone's HEAD alone does not prove its worktree is clean or identical to that revision.
