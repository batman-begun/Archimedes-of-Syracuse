# Troubleshooting

### Voice not working
1. Check `stt.enabled: true` in config.yaml
2. Verify provider: `python -c "import pm; pm.sync_venv(['stt-whisper'], explicit=True)"` or set API key
3. In gateway: `/restart`. In CLI: exit and relaunch.

### Tool not available
1. `hermes tools` — check if toolset is enabled for your platform
2. Some tools need env vars (check `.env`)
3. `/reset` after enabling tools

### Model/provider issues
1. `hermes doctor` — check config and dependencies
2. `hermes auth` — re-authenticate OAuth providers (or `hermes auth add <provider>`)
3. Check `.env` has the right API key
4. **GitHub Copilot** (`copilot` / `copilot-acp`) lives in the `github-copilot` labs plugin (`hermes plugins install github-copilot`); sign in with `hermes auth add copilot` — `gh` CLI logins are not read.

### Changes not taking effect
1. Resolve the affected profile, surface and component; compare on-disk source/config, the loaded registry or consumer, and the session's prompt snapshot separately. A file change does not establish that a running consumer loaded it.
2. For tool/skill discovery or frozen prompt changes, inspect the supported fresh-session/reset behavior at the installed revision. Do not rewrite an existing cached prompt or assume an installed skill's full content is already loaded.
3. For plugin prompt sections, check default callbacks/export offline first, then follow the authorized profile-scoped activation and fresh-session recipe in `references/background-systems.md`. Verify activation at the consumer; do not restart a shared gateway or disable unrelated plugins merely to refresh one profile.
4. For configuration or core-code changes that actually require a restart, verify the installed component's supported reload/restart path and its impact before acting. Keep broader restarts subject to the task's grant rather than using them as the first diagnostic step.

### web_extract shows a stale page (result caching)
`web_search`/`web_extract` cache results for 20 minutes (PR #94618) — a
repeat fetch of the same URL within the TTL is served from cache, which
can look like "my website changes aren't showing up."

Automatic carveouts (always fetched live, never cached):
- localhost / 127.0.0.1 / `*.local` / `*.localhost` / single-label LAN
  hostnames / private + link-local IP ranges (dev servers, hot-reload
  builds, chat-GUI artifact previews)
- URLs matched by `security.website_blocklist`
- failed responses and keyless-rescue-served responses

Developing a site tested over the PUBLIC internet (Vercel/Netlify
preview, ngrok/cloudflared tunnel, staging domain)? Public DNS isn't
auto-carved-out — list the host in config.yaml:

```yaml
web:
  cache_exempt_hosts:      # always fetched live; effective immediately
    - mysite.vercel.app
    - "*.ngrok-free.app"
    - mysite.dev           # suffix match: also covers preview.mysite.dev
```

Blunt instruments: `web.cache_ttl_minutes: 1` (min) or
`web.cache_enabled: false` disables both caches entirely.

### Skills not showing
1. `hermes skills list` — verify installed
2. `hermes skills config` — check platform enablement
3. Load explicitly: `hermes -s name` (or the skill's own `/<name>` slash command)

### Gateway issues
Resolve the launch scope before reading logs. A profile-local CLI can be served by a default-home multiplexer, while Desktop and launchd may write their boot and supervisor evidence under the default Hermes home. Start with `hermes gateway status`, `hermes logs list`, and the effective `$HERMES_HOME`; for a multiplexed gateway, inspect the default-home `logs/desktop.log`, `logs/gateway.log`, and `logs/gateway.error.log` as well as the active profile's logs. Do not assume the profile log is the Desktop log.

For Desktop startup failures, collect a bounded window around the first failure before restarting:
1. Read `desktop.log` and `gateway.log` together and correlate timestamps.
2. Treat `gateway_not_ready` with `state=draining`, `ECONNREFUSED` on the local gateway port, a missing gateway control socket, and `Hermes Desktop is quitting` as lifecycle symptoms until an earlier gateway event proves the cause; they commonly occur after a graceful restart has begun.
3. Find the first preceding gateway event: restart signal, supervisor/launchd exit, startup deadline, configuration/import traceback, or adapter initialization failure. A gateway that eventually logs `Gateway running` has recovered; do not report the intermediate 503s as a persistent outage.
4. Confirm the live supervisor and endpoint with `launchctl print gui/$(id -u)/ai.hermes.gateway`, `hermes gateway status`, and `lsof -nP -iTCP -sTCP:LISTEN`. Check the control socket only after resolving the launch scope.
5. Retry Desktop only after the gateway is stable; use `hermes desktop --skip-build` when the existing unpacked app is sufficient, so build/install noise is not confused with gateway startup.

Do not restart first and then inspect only the newest lines: a restart can replace the original failure with a normal draining window and erase the temporal relationship needed to identify the cause. Preserve the original evidence and label the outcome as recovered, still failing, or unknown.

Common gateway problems:
- **Gateway dies on SSH logout**: Enable linger: `sudo loginctl enable-linger $USER`
- **Gateway dies on WSL2 close**: WSL2 requires `systemd=true` in `/etc/wsl.conf` for systemd services to work. Without it, gateway falls back to `nohup` (dies when session closes).
- **Gateway crash loop**: Reset the failed state: `systemctl --user reset-failed hermes-gateway`

### Platform-specific issues
- **Discord bot silent**: Must enable **Message Content Intent** in Bot → Privileged Gateway Intents.
- **Slack bot only works in DMs**: Must subscribe to `message.channels` event. Without it, the bot ignores public channels.
- **Windows-specific issues** (`Alt+Enter` newline, WinError 10106, UTF-8 BOM config, line endings): see `references/windows-quirks.md`.

### Auxiliary models not working
If `auxiliary` tasks (vision, compression, session_search) fail silently, the `auto` provider can't find a backend. Either set `OPENROUTER_API_KEY` or `GOOGLE_API_KEY`, or explicitly configure each auxiliary task's provider:
```bash
hermes config set auxiliary.vision.provider <your_provider>
hermes config set auxiliary.vision.model <model_name>
```

### API-usage baselines and context-size investigations

1. Resolve the active profile and inspect a bounded sample of its API-call log records. Keep reads read-only and extract metadata rather than copying full logs into the project; logs can contain private text unrelated to the measurement.
2. Build sanitized fixtures from observed variants before writing the parser. Hermes API-call lines may omit cache metadata or include an annotation such as `cache=80/100 (80%)`; accept those variants without dropping the whole call. Treat this as an observed format, not a permanent logging API.
3. On the same captured input, count candidate `API call #` records independently from successful parses. Report parsed, rejected, and missing-field counts; investigate zero or suspiciously narrow output before interpreting totals. Retain a sanitized rejection example when needed to reproduce the mismatch.
4. Represent absent cache information as unknown. Report cache-field coverage and the denominator used for a cache rate; do not call `input minus observed cache reads` uncached input when cache coverage is incomplete. Verify token semantics against the current runtime/provider before adding cache reads to input, since input may already include them.
5. Capture a fixed byte range or bounded time interval and compute all compared aggregates from it. Save the runner's JSON output directly with capture boundaries, source digest, parser revision, and coverage; manually transcribing terminal output loses provenance and can introduce errors. Keep source content private and outside version control when it contains sensitive data.
6. Group metadata by a session fingerprint when needed, and reconcile group totals with the global total from that same capture. A short unsalted digest is a grouping key, not strong anonymization. Preserve call ordering separately; API-call ordinals can restart and do not establish user-turn boundaries.
7. Run the actual CLI against the captured slice after unit tests. Assert coverage and metric consistency, rather than merely checking that some requests and cache reads are nonzero; partial parses can pass those weak checks.
8. Interpret each layer separately: log aggregates show usage, session groups show concentration, and neither identifies system-prompt, memory, tool-schema, or historical-output contributions. Inspect the current context-construction code and documented instrumentation before adding machinery. Evaluate policies on comparable completed tasks, accounting for retrieval, compression, retries, quality, latency, intervention, and verified billing where available.

Use deterministic synthetic retention probes to validate the harness and expose failure modes. Do not present required-key survival or whitespace counts as measured LLM correctness or provider token savings.

### Interrupted model waits and lease-loss diagnosis

- Correlate the exact session and timestamp with active-profile logs before attributing an interruption. `waiting for model response (Ns elapsed)` describes where a cancellation arrived; it is not itself a timeout duration or proof of user Stop. At the installed revision inspect `turn_facade_lease`, `turn_api_call` and retry-backoff paths. A `session_turn_lease_lost` hard interrupt is a direct cause, not the underlying reason renewal missed its deadline.
- Do not infer SQLite contention from a lease warning alone: a deadline-expired branch can emit similar wording before refresh is attempted. Wall gaps support hypotheses only. Do not disable lifecycle/stop controls to force a run through.
- For short custom Responses experiments, inspect the actual post-event idle watchdog and retry/recovery defaults before assuming the total turn budget bounds one API call. A supported local timeout override is a new frozen experimental setting, not a production repair. Retain failed attempts and unreported usage. Use the outer-supervisor procedure below to exercise typed timeout receipts and child cleanup; do not promise finalization after the supervisor itself is forcibly killed or the filesystem fails.
- If the official auxiliary approval route is denied while the main route works, distinguish the routes, stop permission retries, and never copy approvals, spoof client identity or disable safety gates. A separately declared file-only task with external grading can be a narrower alternative; it is not equivalent to restored terminal autonomy or worker-executed RED/GREEN.
- Make hidden grader requirements explicit in the task contract, including log prefixes. A fixture ambiguity can explain a failing arm without proving the intervention caused degradation. An arm with no successful tasks has undefined tokens per success and cannot win from its smaller request total. Preserve original failures rather than fixing exported evidence to make it pass.
- When exporting public task artifacts through text readers, verify source/export byte lengths and SHA-256: text views can drop the final newline, breaking immutable-input grading. Keep generated evidence unchanged even if it contains static-analysis warnings; report those separately from executable correctness.

### Completed-task context experiments

- Test the evaluator itself against every literal documented positive example and a deliberately incomplete implementation (for example, prefix-only parsing). More hidden cases do not compensate for omitting the actual public contract. When changing a rubric after inference, preserve the frozen evaluator and historical manifests, and label expanded current regrades separately.
- Preserve exact source snapshots when freezing a live pilot. Compare each snapshot digest with the recorded run manifest and report current source drift separately; matching the two arms' recorded hashes alone cannot establish source availability. Recovering hash-matched bytes establishes source provenance, not deterministic inference reproducibility.
- Protect admitted-run accounting against grader failures: persist a sanitized exception class, typed failed state and available usage, with cleanup in finally. Missing immutable inputs must fail grading. Retain unknown usage as unknown and generate scoped prior-run accounting reproducibly; these measures do not guarantee receipts after OS kills or file-system failures.

1. Define an executable task outcome before choosing an intervention: a reconciled artifact, a tested code repair, or a verified continuation under corrected instructions. Use public deterministic operational fixtures when private replay data is not authorized, and label them constructed development workloads rather than claiming they represent all user work.
2. Keep the grader outside the agent's task workspace and score the resulting artifact independently. Check exact values/types and integrity of immutable inputs; otherwise a run can appear successful by changing the problem rather than solving it. Test that missing, malformed, and incorrect artifacts fail. Describe confinement honestly: workspace instructions and Python `-I` are not an OS sandbox.
3. Trace the installed execution path before launching a worker. Consult `hermes chat --help` and the actual CLI dispatch/runner when isolation matters; a subprocess can still route through the live gateway, inherit profile customizations, trigger background reviews, or write shared memory. Do not infer isolated compressor settings or absent production effects from a new process or session label.
4. Freeze task and runtime revisions, policy settings, paired inputs, scoring, and run order before A/B execution. For skill interventions, record content hashes for each loaded skill and reference, retrieval inputs, tool schemas, model/route and fallback/retry settings in the run manifest. Use frozen evaluation copies or an explicitly authorized isolation mechanism rather than silently pausing production reviewers; background mutations can otherwise change an arm mid-run. Separate development from held-out cases before inference. Start with one inference smoke run to validate the path, then a bounded comparative pilot. Keep stable instructions and tool availability identical except for the declared intervention; unrelated prompt removal or tool restrictions confound the result.
5. Bound total admissions, per-run iterations, wall time, concurrency, and cumulative reported tokens before starting. Record failed runs and auxiliary work. A cumulative admission threshold is not a hard in-flight cap: if an admitted run crosses it, retain the usage and stop new admissions rather than hiding the overrun. Do not treat an experimental envelope as standing permission for unlimited inference or alternate paid providers.
6. Preserve typed completion state, tool execution, artifact grade, token/cache metrics, latency, and human intervention independently. Review small paired results as feasibility evidence, not statistical equivalence or platform-wide effectiveness. Do not expand an inconclusive pilot merely to obtain a favorable outcome; choose the next bounded experiment from the observed gap.

### Outer supervision of bounded research workers

1. **Separate admission from worker execution.** Validate finite positive deadline and finite nonnegative termination grace before creating a run. Reserve a new private directory exclusively and persist an admitted receipt before launching. Refuse reuse of existing directories, because replacing an unresolved or stopped run can erase lifecycle evidence. Do not automatically retry or rearm.
2. **Launch with an explicit working directory and process group.** On a supported POSIX host use `subprocess.Popen(..., cwd=run_root, start_new_session=True)` and private stdout/stderr files. Omitting cwd lets test and worker artifacts land in the repository. Keep generic subprocess tests separate from paid-model admission and preserve the existing worker's route and permissions.
3. **Enforce deadline and Stop through finalization.** Use a monotonic outer deadline, handle SIGINT/SIGTERM in the supervisor's main thread, terminate the worker process group, escalate resistant children to SIGKILL and reap the direct child. Preserve Stop and deadline as terminal outcomes even if a late worker receipt claims success. Keep a captured-stop flag through terminal save and handler handoff; after restoring prior handlers, reconcile any stop captured during that interval and persist `stopped` again when needed. Checking the flag only before saving can leave a success receipt for a stop your handler actually received. Define the handoff explicitly: signals received after restoration belong to the caller's handlers again. Process groups do not contain descendants that deliberately escape them.
4. **Bound telemetry processing, then validate evidence.** Read only bounded regular files, reject symlink/FIFO telemetry, and contain malformed or excessively nested JSON. After `fstat`, read the captured file size rather than allocating the maximum permitted read for every small file. Do not pass a whole worker-controlled log into an unbounded `splitlines()`/per-call-list parser: newline-heavy input can amplify memory well beyond its byte size. Scan incrementally with explicit line-count and line-length limits and aggregate counters without retaining every record. Report oversized/skipped lines and unexamined suffix coverage; partial observed usage remains a lower bound, not complete accounting. Do not trust exit zero alone: require consistent completion, no failure/interruption, artifact grade, immutable-input integrity and tool-use evidence before reporting success. Preserve the worker receipt and export an allowlisted summary without arbitrary fields, commands or exception text.
5. **Recover available usage without double-counting.** Treat completed-call logs and final counters as overlapping views; do not sum them as independent usage. For the same main-loop scope, retain the greatest validated cumulative/lower-bound count and label its provenance. Missing in-flight, failed-attempt, auxiliary and invoice usage remains unknown, not zero.
6. **Exercise failure paths and boundary windows.** Test ordinary failure, worker SIGKILL, supervisor SIGTERM, deadline with a SIGTERM-resistant worker, missing/invalid result, malformed telemetry and launch failure using real subprocesses. Add a deterministic terminal-save timing hook that delivers a real SIGTERM after the normal stop check; verify both the returned state and persisted receipt are stopped. Do not rely on random sleeps to hit this narrow race. For parser bounds, create adversarial newline-heavy and oversized-line fixtures before allocation tracing, then use `tracemalloc` or an equivalent probe to assert a working-memory ceiling and explicit incomplete coverage. Watch the regression fail before fixing it. Run the actual CLI on a deliberately non-inference failure path to verify receipt placement and exit status, then run the full regression suite. Preserve the failed review and request bounded recheck after corrections; local GREEN is not independent approval. These checks prove local process handling, not a newly completed live-model task or production coverage.
7. **State durability limits precisely.** Atomically replace the supervisor's own receipt using a private same-directory temporary file and file fsync. If the supervisor itself receives SIGKILL, the host fails or storage is unavailable, preserve the last observed admitted/running state as unresolved; never infer success or replay automatically. An atomic receipt is not a universal crash-durability guarantee or an OS sandbox.

### "Reset permissions" / auto-approving everything
See `references/security-privacy.md` — wipe the "Always allow" stores, don't touch yolo mode.

