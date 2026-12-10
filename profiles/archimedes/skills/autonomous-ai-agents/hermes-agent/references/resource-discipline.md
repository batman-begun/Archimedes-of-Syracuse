# Inference resource discipline

Use existing mechanisms before adding another scheduler/proxy. Separate logical iteration/retry/concurrency/run-time limits from a hard aggregate admission budget. A finite per-agent budget does not cap all children, auxiliaries or upstream in-flight calls. Missing prices/usage are UNKNOWN, not zero; cache tokens are not a bill.

## Evidence and deployment
- Read actual profile defaults and installed request-hook contracts. A frozen session policy may not follow new agent/delegation/compression defaults even when max_turns refreshes. Never force adoption by editing session DBs/prompts.
- Meter only allowlisted metadata; hash opaque IDs and exclude bodies, endpoints and arbitrary error text. Verify main/aux/child coverage separately. Do not emit fixtures into the production ledger or create paid calls merely to produce telemetry.
- Treat pre/post/error as correlation inputs, not guaranteed physical-attempt boundaries. Some native main success posts omit retry_count although pre/error include it and a request ID spans retries. Missing ordinal is unknown. Serialize correlation/write; join only supported identities, expose ambiguity/unmatched diagnostics, and test exact installed shapes.
- Hold a single SQLite read transaction across totals and grouped aggregates. Derive completeness from merged token columns, preserve valid zero, test conflicts/replays, and expose both durable identity gaps and process-local observation failures in top-level degraded coverage.
- Verify real traffic separately from fixtures and registration. Keep mid-request activation gaps and unresolved outcomes; never clear history merely to make status green. No net-savings claim without comparable completed-task evidence including retrieval/compression/retry/review costs.
- Prefer native deterministic tool-result pruning when eligible: archive originals first, preserve current-turn/recent-tail guards, retain data if archival fails. Account for cache-prefix invalidation and minimum reclaim; smaller context alone does not prove cheaper or better work.

## Runtime and rollback pitfalls
- Native Plugin Doctor isolates HERMES_HOME. A profile-pinned plugin may intentionally register nothing there; separately verify exact hooks/commands in the approved profile and running gateway.
- Source-install launchers isolate sys.path and clear PYTHONPATH. Run stdlib unittest discovery directly; for a custom local verification script use the installation's runtime_command(code=...) contract or its actual interpreter plus hermes_bootstrap and runpy.run_path, not repeated PYTHONPATH guesses.
- Preserve source bytes, including terminal newline, when copying reviewed files through text tools. Use hashes/no-index diff to distinguish a placement-only change from a semantic edit before activation claims.
- Check installed unload semantics: supported forced rediscovery removes manager-owned hooks/commands; already-wired platform adapter callbacks are distinct. Do not generalize the callback restart caveat to an ordinary observer-only plugin. Verify disable/reload receipts; never restart shared gateways without applicable authority.
