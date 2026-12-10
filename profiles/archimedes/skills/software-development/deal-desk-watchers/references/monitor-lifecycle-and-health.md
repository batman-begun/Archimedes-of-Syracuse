# Monitor lifecycle, health and verification recipes

Use this reference when a watcher crosses a scheduler/worker boundary, reports generic failures, or needs a multi-channel regression matrix. Inspect the installed consumer before applying any protocol-specific technique.

## Terminal handling for hash-based monitors

1. Trace the exact sequence from worker exit/stdout through native hash comparison to model admission. A new successful terminal sentinel can look like changed source data and trigger inference.
2. Verify the trusted profile root, deployment/control/job identity and monitor entrypoint before cleanup. Preserve STOPPED/EXPIRED; pause only the owned native job and require no pending slot. A retained due timestamp alone is not firing eligibility.
3. For an already-initialized hash-based monitor, replay only the previous complete payload whose byte hash matches the native stored output hash. Require the expected payload type and owning job identity. Missing payload, malformed data, mismatched hash/identity or unverified cleanup must remain fail-closed; do not fabricate a harmless-looking baseline.
4. Test both the native unchanged-output gate and the installed terminal entrypoint. Capture exit status, empty/sanitized stderr, exact output hash and unchanged control/native/pipeline semantics. A direct invocation proves this entrypoint, not an autonomous timer or cancellation of an in-flight provider call.
5. Keep the historical grant and manifest immutable when their deployment is terminal. A repaired source pin set belongs to a separately authorized future deployment, not a silent renewal of the old one.

## Process-boundary diagnostics

- Read stdout and stderr concurrently under separate caps and a whole-worker deadline; draining only one pipe can block on the other. Kill and reap on timeout or overflow, close streams, and never send partial/truncated stdout to the model.
- Forward only fixed allowlisted denial codes and error categories. Do not forward raw exception messages or unrestricted class names; both can contain private or attacker-controlled text.
- Persist fixed source phase/class evidence through the existing observation store. Distinguish import/config loading, connection, TLS, protocol and authentication where the evidence supports it. An IMAP protocol exception alone does not prove invalid credentials.
- Test arbitrary stderr, a stderr flood, partial stdout followed by failure, invalid UTF-8, timeouts, and normal successful output. Verify both non-leakage and prompt process cleanup.

## Source health and stable change signals

| Observation | Report and control behavior |
|---|---|
| Recent complete read with no events | Fresh complete; an empty event set is meaningful only within that read scope. |
| Recent partial read | Partial/UNKNOWN at its actual coverage grain; preserve valid observed events but do not advance an incomplete cursor. |
| Connection/config/protocol failure | Failed/UNKNOWN, not no-reply; preserve prior cursor and unattempted actions. |
| Old last source check | Stale regardless of whether cron recently ran or remains enabled. |
| No observation | Never checked, not healthy empty. |
| Missing timezone, malformed or implausibly future timestamp | Invalid timestamp; do not treat it as fresh. |
| Terminal application control | Inactive monitoring even if a historical schedule definition is still present. |

Build model-facing change signals from stable normalized channel/quality counts and fixed failure categories. Test partial → failed → recovery transitions even when no buyer events arrive: generic source_error/source_incomplete alone can make an outage hash-identical to pre-existing partial coverage. Exclude poll timestamps and ordering noise; preserve admission caps and unresolved-disposition semantics.

For health-only inspection, open SQLite with URI mode=ro and query_only, reject unsafe/out-of-scope or missing files without creating them, and derive effective expiry without persisting it. Inspect convenience snapshot methods before using them: a method named snapshot may acquire a write transaction and commit expiry. A health command's exit0 means inspection succeeded, not that sources are healthy.

Keep exact-header reply coverage separate from embedded-only delivery-status linkage. Do not widen mailbox reads merely to turn a partial indicator green. A successful current read does not prove continuous monitoring or uniquely explain an older failure whose detail was discarded.

## One-shot buyer reply check

1. Open the Desk SQLite URI with `mode=ro`; inspect `PRAGMA table_info(threads)` before selecting native thread IDs, account, expected actor, anchor and sent timestamp. Join to the opportunity stage so you only query admitted existing threads. Read exact public post/anchor and response pagination for public channels; unrelated comments, or replies without verified actor identity, do not establish buyer assent.
2. For authorized Gmail IMAP, use `LIST` to discover the Inbox, All Mail and Spam coverage available to the adapter and use `select(..., readonly=True)`. Use bounded UID searches anchored to the tracked send date, matching `In-Reply-To`/`References`, the expected sender and `X-Failed-Recipients`. Where supported and within the read grant, add a delivery-notice search for the exact recipient in messages from the mailer daemon or postmaster; some notices carry the failed address only in the body. Verify exact linkage and sender on each hit rather than accepting a header substring or sender-only search result as attribution. Deduplicate the same message across folders. Record unqueried folders, alternate senders, unlinked replies and undiscoverable notices as coverage limits.
3. Fetch only matching messages, using bounded `BODY.PEEK` and comparing `FLAGS` before and after when reading bodies. Keep the private receipt minimal: check times, requested IDs, folders/pages covered, classified observations and sanitized errors. Persist the channel receipt before invoking the next adapter; compute covered-thread and event counts from those receipts, not from the Desk stage or watcher counters.

## Multi-channel integration matrix

Exercise more deals than one batch and a third synthetic channel. Include a failing channel and confirm other batches progress. Test:

- Exactly one observation for each requested thread; missing, duplicate or foreign observations fail closed.
- Foreign/duplicate events and cursors, malformed actor values, adapter input mutation and thrown exceptions.
- Incomplete reads preserve cursors and pending actions.
- Legitimate nullable source_url: email events need not have public URLs.
- Unsupported platforms produce attributable UNKNOWN without dynamic imports or invented capabilities.
- Read registration never selects or grants an outbound transport.
- A changed transitive local dependency is rejected before collection, not merely a changed top-level worker.

Bounded round-robin calls demonstrate a collection seam, not persistent fairness across repeated process timeouts. State whole-pass deadlines, pending-event limits, payload caps and deployment enrollment constraints explicitly; add durable resumption/backpressure only when the required workload justifies it.

## Reproducible local verification

Resolve PROFILE_HOME, an exercised compatible PY, repository root and actual test discovery pattern first. For repositories using the deal-desk unittest layout, the exercised command shape is:

```sh
env HERMES_HOME="$PROFILE_HOME" TMPDIR="$PROFILE_HOME/cache/scratch" PYTHONDONTWRITEBYTECODE=1 "$PY" -W error::ResourceWarning -m unittest discover -s tests -p 'test_deal_desk*.py' -q
```

Use contextlib.closing(sqlite3.connect(...)) for fixture connections; a SQLite connection context manager handles transactions but does not close the connection. Do not ignore finalizer ResourceWarnings merely because unittest prints OK.

Compile without scattering bytecode into source or the installed profile:

```sh
env PYTHONPYCACHEPREFIX="$PROFILE_HOME/cache/scratch/watcher-compile-cache" "$PY" -m compileall -q <source-directory> <installed-wrapper>
git diff --check
```

Record the exact command and discovery pattern with each test count. Do not add overlapping reviewer totals or assume a different count is a regression without comparing collection scope.

Before installation, compare final hashes against the reviewed artifacts and preserve the exact existing wrapper bytes. If a text reader normalizes a final newline, select reconstructed bytes only when their independently computed digest equals the reviewed source digest; never silently normalize code and claim byte identity. After writing, verify the actual installed bytes and exercise the safe installed path. Compare control, grant, manifest and pipeline hashes or documented semantic projections before/after; reconcile any unexpected change before repeating an uncertain action.
