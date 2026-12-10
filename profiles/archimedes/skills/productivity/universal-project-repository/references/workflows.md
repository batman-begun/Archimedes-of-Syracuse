# UPR workflows (read only the section you need)

Contents: Classify · INIT · RESUME · CHECKPOINT · AUDIT/MIGRATE · REVIEW-PACKET · PORTFOLIO · README and showcase pass

## Classify
Match scope and permissions to the task: INIT, RESUME, CHECKPOINT, AUDIT, MIGRATE, REVIEW-PACKET or PORTFOLIO. Apply UPR at project inception (even before code or artifacts exist), when adopting an existing repo, at substantial handoffs, and when auditing structure. For a small ephemeral answer, do not create a repo unasked. Honor explicit standing permissions within their scope. Mixed domains inherit the union of applicable profile requirements.

## INIT
1. Inspect location, tools, size, risk, domain, intent and privacy. Reuse an existing repo when appropriate; avoid duplicate sources of truth. If enough is known, proceed with documented assumptions; unresolved sensitive or irreversible choices stay blocked. Pick profile(s) and tier based on the intake rules in SKILL.md. Default to private/local.
2. Establish project identity, the role map and the current intent baseline. Keep raw story separate from approved truth. Mark unknowns; never promote an agent guess to canon. Use `assets/record-templates.md` and `repository-contract.md`.
3. Scaffold the smallest honest structure. Keep native layouts (`src/`, `chapters/`, `notebooks/`…); do not wrap working software in `workspace/` to satisfy a tree. Optional: `python scripts/upr.py init TARGET --id ID --title TITLE --profiles software,knowledge [--tier lite|micro|standard|extended]` as a dry-run, then `--apply` only for authorized local writes. The script writes placeholders only; no Git or network action.
4. Apply every chosen profile's obligations and write real verification commands or manual protocols. For software, implement actual guards where feasible and distinguish configured, executed, enforced, unavailable and pending. Where evidence cannot be gathered, say so.
5. Apply the README and showcase pass for the intended audience. Run `python scripts/upr.py check TARGET` (and `--strict` once populated). Fix structural errors; review warnings. Verify role maps, authority, privacy and substantive quality separately. Commit or push only if permitted, and record the actual revision once known.

## RESUME
1. Read applicable repository instructions first, then `PROJECT.json`/`PROJECT.yaml`, state and current intent. Capture branch/revision or snapshot identity. Check for dirty work, conflicts, stale pointers, concurrent actors. Do not overwrite user changes.
2. Load only the relevant approved knowledge, constraints and profile instructions. Inspect actual artifacts and prior evidence as needed. Load history on demand to answer "why", not wholesale. Reconcile recorded state against the observable repo and note discrepancies. When an entrypoint still says pending/NOT_RUN but a later receipt claims success, inspect the exact target and its source revision before choosing either account; a later verified receipt supersedes only its tested scope. For context-delivery claims, prefer the host-persisted serialized prompt over a model repeating a source hash. Keep resolved uncertainties out of the current frontier while preserving their explicitly superseded history.
3. Restate the scoped task and acceptance criteria; identify gates and unknowns. Make no unilateral change to locked intent/canon, safety rules or unrelated components.
4. At substantive boundaries run CHECKPOINT; never end a material build with only chat memory.

## CHECKPOINT
1. Record what changed and why, actual revision or artifact IDs, checks/reviews actually executed and their target source, pending issues, authority, next actionable step and impact on canon/requirements. Keep pre-edit passing tests distinct from an untested final patch; a final diff is not covered merely because its predecessor passed.
2. Update current status in place and append or explicitly supersede durable decisions. Advance authoritative pointers only for justified, approved changes; refresh affected showcase claims. Avoid duplicate summaries with divergent truth. Use the existing authoritative state/checkpoint where adequate rather than inventing a parallel status ledger.
3. At a forced execution boundary, record unfinished acceptance checks, any admitted attempts and uncertain effects, the exact next verification and whether execution continues anywhere. Do not mark the task complete, imply a background continuation exists, or reopen a stopped lifecycle. On return, reconcile the checkpoint and existing attempts before another admission; do not regenerate frozen inputs or replay work merely because conversation context was lost.
4. Checkpoint at meaningful boundaries, not every turn. If file or remote tools are unavailable, return a handoff packet labeled NOT SAVED.

### Scoped before-images and rollback
Before editing managed files, capture their bytes and compute the before-image manifest from those saved bytes in the same snapshot. Check each copy against its source before relying on it. Recheck the snapshot/manifest when reconciling delegated edits; a delegate's report of a backup is not proof that the parent's rollback artifact matches.

If declared hashes disagree with saved bytes, reconcile each target separately: preserve the original manifest and images, hash the actual saved bytes, compare them with contemporaneous pre-edit receipts and the exact recorded after-image, and append the evidence and remaining uncertainty. Do not silently repair an original digest or assume every target is invalid because one entry differs. Independently corroborated preimages can support a narrowly scoped rollback decision while the cause of the bad declaration remains unknown; an uncorroborated preimage remains unresolved.

Distinguish provenance from current restore eligibility. Restore only exact managed targets whose current hashes still match the recorded after-state, because later edits invalidate that condition even when the old backup is sound. Exclude unrelated or terminal operating records from a documentation rollback; a matching saved copy is neither a lifecycle grant nor permission to overwrite concurrent work.

## AUDIT / MIGRATE
Read `migration-and-portfolio.md`. Audit read-only first; map existing evidence and role equivalents; preserve Git history and native build/publish paths; propose minimal reversible changes. Do not silently relocate files, rewrite history or clean untracked data. Include the README and showcase pass when auditing the human entrypoint. Migrate only with authorization; validate before and after, check downstream references, state a rollback. Report PASS / PARTIAL / BLOCKED with concrete evidence and limits.

## REVIEW-PACKET
Read `independent-review.md`. Use distinct reviewer contexts at design and artifact boundaries. Reviewers get an immutable target, approved intent/criteria, relevant evidence and necessary access, not the builder's conversation or advocacy. Prefer blind-first, sequential disclosure. A fresh session alone does not prove isolation; if isolation is unavailable, label the review CONTEXT-SHARED (non-independent). Preserve dissent. The owner decides; hard gates should execute outside builder control.

## PORTFOLIO
Read `migration-and-portfolio.md`. An optional master index repo maps projects, relations, states and shared skill versions; the child repo stays canonical. Do not embed private cross-project material in public repos. Search/indexing and orchestration are separate capabilities. Use allowlisted pointers and refresh status from authoritative sources.

## README and showcase pass

1. Identify the intended readers and the current project stage. From the root README, verify that a new reader can find the purpose, first useful action and authoritative records.
2. For public-facing work, select one representative result when available. Apply the domain guidance in [domain-profiles.md](domain-profiles.md#choose-an-example-for-the-intended-reader). Open the example and follow its links through the exact input or source revision to the evidence and the replay or critique steps. State unrun checks and known limits.
3. Check sharing authority and rights for the exact text, media, evidence and links before publication. Review [privacy-and-assets.md](privacy-and-assets.md), including staged content and relevant history. Verify public paths from an audience-equivalent access context when possible. Keep unapproved examples in their authorized scope.
