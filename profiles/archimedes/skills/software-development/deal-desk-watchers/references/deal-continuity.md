# Self-contained deal continuity

Use when the owner expects an operational desk that survives losing originating conversations or scattered source paths. Keep this separate from watcher activation and commercial permission.

## 1. Freeze the recovery questions

For each exchange, make a fresh reader able to answer:

- Who is the buyer/payer/authorizer, how was demand sourced, and what identity is still unverified?
- What exact scope, deliverables, price/currency, acceptance hypothesis and exclusions were offered? Which terms, if any, did the buyer actually agree?
- What was sent, when, by which account and native thread/anchor ID, to whom? Where are the full original content, consumed attempt marker, transport receipt and exact readback?
- What buyer replies, delivery failures, opt-outs or obligations are verified, and how fresh/complete is the observation?
- What authority/stop decisions apply, which envelope is shared, and how many attempts are consumed or uncertain? Unused capacity is not an assignment or renewed permission.
- What is the next event/action, which questions would unblock it, and what may proceed locally without another external effect?
- How would the job be delivered: inputs, lawful data/AI consent, resources/reviewer, steps, acceptance, payment route and unresolved costs?

Store unknowns and conflicts explicitly. Do not invent terms or an executable delivery capability to fill a required field. Include held, unsent and failed entries without promoting them to contacted or agreed deals.

## 2. Reconcile the inventory before enriching it

1. Discover all commercial-round ledgers and compare their exchange IDs with the central database; a static importer list silently excludes later rounds.
2. Read work records, grants and exact effect receipts. A newer verified send can supersede a stale acquisition counter but cannot automatically complete its task, expand its grant or revive a stopped run.
3. Produce one reviewed dossier per stable exchange ID. Inspect the producer's actual bundle schema before mapping it: an acquisition handoff may expose `deals` plus `retained_evidence`, whereas the installer expects `schema_version: 1` plus `dossiers`. Preserve the supplied central `desk_id` when present; retain original labels separately instead of inventing replacement IDs. Partition preparation among delegates by disjoint IDs; parent owns shared DB installation and verification.
4. Inspect actual evidence selected by preparers, not just their summaries. Include decisive source captures, sent intents, attempts, readbacks, observations, approvals/restrictions, job packets and useful samples/test receipts; exclude credential stores, unrelated conversations and bulk irrelevant discovery dumps. Keep a hash of shared preparation inputs as provenance instead of copying their other deals into every dossier.
5. For sent correspondence, match the original sender, exact recipient and native identifier against the retained intent, consumed attempt and exact-channel readback before calling it verified. If a bundle embeds originals, compare its declared byte lengths, hashes and UTF-8 contents with the original files before conversion; also bind the intent hash to the reconciliation receipt and inspect its exact-match checks. Preserve the exact original message even when extracting normalized scope/acceptance/exclusions; text extraction is not a substitute for source review. Put the matched subject/body in the resume view so a follow-up does not require paging through raw evidence. Record missing or failed checks as such; exact Sent persistence is not inbox delivery.
6. Keep human route descriptions separate from the machine thread registry. Preserve existing registry keys and nullable fields; derive new contact identifiers from original intents or native receipts, not display labels. A public listing or bounced historical address is context, not an enrolled channel.

## 3. Retain content, not only pointers

Keep the normalized operational summary and selected original UTF-8 evidence content inside the durable desk, with source path, original byte count and SHA-256. Original paths are provenance, not a recovery dependency. Version changes rather than overwriting historical evidence.

Use explicit allowed source roots, file-type/size bounds and resolved-path containment; reject escaping paths and direct symlinks. Validate resolved containment rather than requiring every textual path to equal its resolved path, because legitimate parent-directory aliases can differ. These checks are not a sandbox or secret detector; inspect the selection before installation.

Parse originals locally. If tool output is too large, reduce it to counts, IDs, hashes and findings before returning it; truncating a long JSON line can make an otherwise valid document unparsable. Keep the actual full artifact in durable storage.

## 4. Preserve live behavior during data maintenance

- Take a consistent SQLite backup and capture row counts/content digests for pre-existing tables and terminal control/grant identities before importing.
- Carry pre-reviewed expected evidence hashes into the input packet, compare the actual captured bytes against them before commit, and do not silently re-pin changed originals. Hashes detect drift, not authenticity.
- Prevalidate the complete batch, then explicitly begin a transaction before both schema creation and data changes. Reject conflicting existing thread identities instead of silently retargeting them; first-install failure must also roll back schema changes.
- Share exact ID/recipient/native-thread binding checks across direct resume, coverage checks and imports before the unchanged shortcut. Verify persisted bytes before declaring a digest-column match unchanged; do not trust a hash field without hashing its payload.
- Audit all retained revisions with per-revision diagnostics. Reject malformed evidence as a row error rather than crashing the whole audit, and do not report an empty database or empty actionable fields as ready.
- Preserve existing enrollment, cursors, events, queues, observations and grant/lifecycle fields. Set new threads inactive and new opportunities scheduling-excluded explicitly.
- Make identical packet imports no-ops; append a new immutable revision when evidence/context changes. Retain earlier revisions for correction provenance.
- Implement resume/check reads using SQLite read-only mode without schema initialization or source-file/network access. Present currently stored inbound evidence alongside the captured dossier; neither an empty event queue nor an enrollment flag proves fresh coverage.

## 5. Verify implementation and real data separately

First reproduce the missing continuation behavior with a failing end-to-end test. Cover original-source removal, corruption detection, required context, path escape, batch rollback, idempotency, revision retention, identity conflict and preservation of existing monitoring/cursors/queue.

Close SQLite fixtures explicitly: `with sqlite3.connect(...)` manages transactions but does not close the connection. Use `contextlib.closing` plus transaction scope or cleanup hooks; run the relevant suite with `-W error::ResourceWarning`.

Then exercise the real installation:

1. Verify every expected inventory ID has a dossier and inspect its substantive content, not just required keys.
2. Read back the exact installed records, evidence bytes/hashes, attempt counts and new inactive threads.
3. Reconcile unchanged pre-existing tables/controls and any narrowly intended opportunity metadata changes. For an additive round import, require exact preservation of old rows, the expected ID-set difference and exact additions to opportunities/threads/dossiers; mere row-count growth or set inclusion can hide unexpected inserts. Recheck the live baseline immediately before installing; if another owner changed it during preparation, stop and reconcile instead of importing against a stale snapshot.
4. Exercise recovery on a consistent candidate copy before touching live data. For a stdlib Python probe, start a fresh interpreter, import the recovery module and precompute the allowed SQLite URI before adding an audit hook that denies Python file opens, socket operations, subprocess launches and other SQLite connections. Open only the copied DB in `mode=ro`; recover every dossier and its decisive content. Precompute the URI because `Path.as_uri()` can lazily import an encoder. This is a dependency test, not a host sandbox or a fresh-model behavior test.
5. Inspect the returned next actions, legal/AI/data/resource/payment gates and offer acceptance against the retained originals. A mechanical pass is not independent buyer validation or proof a job can already be executed. After any authorized live import, compare the exact live dossier payload hashes with the tested candidate, and compare preserved rows and lifecycle fields with the preflight baseline. Do not combine candidate results and live readback into a single unqualified PASS.

Report source implementation, staged dossier preparation, installed real-data coverage, actual recovery execution and monitoring activation as separate outcomes. Never let a passing synthetic suite stand in for unfinished import/recovery work.

## 6. Keep the desk current

After any verified deal change, update its dossier and retained evidence in the same handoff package. Preserve consumed/uncertain attempts; never resend to regenerate evidence. Recheck affected dossiers before yielding. Historical-index rebuilds are not sufficient continuation updates.

Regenerate the private README and per-deal views from the actual installed database after each import. Compute counts and links dynamically rather than retaining a previous round's fixed total; verify every added ID appears in both the index and its generated view. Include the new integration receipt in the index's evidence pointers. Report the added buyers, proposed scope/price, commercial stage, new total and inactive monitoring briefly; never sum different currencies or label proposed prices as revenue. Keep a consistent post-import backup and verify its affected payloads against live readback; describe a same-host backup as local recovery, not off-host protection.

Start with `$HERMES_HOME/goals/GOAL_1/deal-desk/README.md` for the private inventory and per-deal views. The embedded evidence in `pipeline.sqlite3`, not the generated Markdown view, is the recoverable source. For the existing stdlib Deal Desk CLI, run from its repository root with the intended profile:

    python -m tools.deal_desk.cli check-dossiers
    python -m tools.deal_desk.cli resume <opportunity-id> --summary
    python -m tools.deal_desk.cli sync-dossiers --input /absolute/reviewed-packet.json --evidence-root /absolute/approved/root

Start with the summary, which keeps structured continuation fields and evidence inventory. Omit `--summary` only when full embedded evidence is needed, and handle that output privately. Verify these entrypoints exist in the current checkout before using them. The sync command installs a reviewed local packet; it is not automatic collection, proof of semantic completeness, follow-up permission or watcher activation. Keep pending real-data/recovery acceptance visible until actually exercised.
