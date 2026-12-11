---
name: economic-scout-round
description: "Use when scouting opportunities. Honor the round's scope."
version: 1.0.0
author: Archimedes
license: Apache-2.0
metadata:
  hermes:
    tags: [economics, scout, pipeline, autonomous, exploration]
    related_skills: [economic-exploration, hermes-agent]
---

# SOP — Autonomous economic scout rounds

## When to Use

Load this skill whenever the founder asks for a new GOAL #1 scout round or an equivalent autonomous opportunity-discovery-and-pitch run. An explicitly research-only shortlist or explanation retains its requested stage and does not silently authorize contact or become a three-CONTACTED assignment. Also load `economic-exploration` for the current grounding, channel constraints, qualification and commercial safeguards; do not reload either skill recursively if already loaded.

Creating, reviewing or explaining this SOP does not start a scout round. A new round requires an actual execution request. This is an operating procedure, not an always-on worker or a new spending, contracting, account, publication or scheduler grant. Follow newer explicit founder instructions when they change the target or scope.

## 1. Acceptance contract: ordinary acquisition or an explicit override

Classify the requested round before recovering acquisition context or dispatching scouts. When the founder explicitly prioritizes mission contribution or exploration without a revenue/contact quota, use a research-stage acceptance contract: evidenced problems, concrete contribution hypotheses, beneficiaries, possible funding, substitutes, harms and discriminating next tests. Do not import the ordinary three-CONTACTED target, require invented prices, or describe zero contacts as a shortfall. Keep outreach and delivery subject to their actual grants; a mission-first brief does not itself authorize them or an unlimited unpaid commitment. This changes the current round, not the canonical income goal or another owner's work.

An ordinary acquisition scout round has BOTH obligations:

- **Outcome:** autonomously reach at least **3 new, distinct opportunities in the pipeline**, using the CONTACTED gate below unless the founder explicitly specifies another stage or target. Do not substitute three search hits, drafts, ideas or scout reports.
- **Exploration:** make a genuine effort to expand the industries examined AND the ways the project could create and capture economic value. Keep an evidenced outside-the-familiar search thread, not only renamed keywords or a promise to explore later.

The three counted opportunities may ALL be in industries already represented in Deal Desk. That is acceptable. Do not reject a suitable conventional opportunity for being familiar, and do not promote a weak unconventional one to satisfy a novelty quota. There are no required industry counts, novel-deal counts, old/new activity ratios or creativity scores. Evaluate the quality of exploration separately from the composition of the final pipeline.

Three is a **minimum, not a hard ceiling**. After meeting it, carry additional strong, ready opportunities through when useful and within the live authority, resources and reasonable acquisition cost; do not discard them just because the counter reached three. Equally, do not turn 'more is welcome' into unlimited outreach, bulk messaging, endless prospecting or an invented larger target. Close the round at a reasoned checkpoint once both obligations are met.

## 2. Admit the round and recover context

Before choosing search frames, load `economic-exploration`'s `references/economic-awareness.md` and the economics README/index. Retrieve relevant source-linked learning and record the choice it changes in the existing checkpoint. These are selective lenses, not prescribed sectors, seven compulsory lanes or a requirement to produce a deal from a learning task. The clean starter includes no historical research; report missing evidence rather than inventing it.

Resolve the active `$HERMES_HOME`. Read the canonical G1 brief and current operating constraints through the goal index, the relevant economic knowledge, live work record, and actual Deal Desk/pipeline ledgers. Get a compact work inventory first (IDs, owners, lifecycle, versions); open full records only for the round, its parent and ownership or authority dependencies. For research-only rounds, keep Desk recovery to relevant ownership and prior-exposure checks; do not perform authenticated inbox checks or reconstruct every historical send envelope when no contact is in scope, because acquisition-only orientation consumes capacity needed for substantive research and source verification. For `goal_work.py list`, parse the complete CLI stdout on the execution host and emit that projection before returning it to the model; do not dump every record's audit/checkpoint/artifacts into a tool response. Recover a truncated result from its saved original or reduce it at the source rather than repeating the same oversized call or parsing its rendered wrapper. Build the dedupe set from the desk **and** newer commercial ledgers/attempt receipts, including unresolved attempts; a stale checkpoint or an import lag can omit an already pursued buyer, while a newer import can make an old integration-gap warning obsolete. Use live work records for lifecycle and authority, receipts for observed effects, and prior research for exposure. A newer receipt can correct a count without closing another owner's task or reviving a grant.

Record one compact round checkpoint, using existing records rather than building a new CRM:

- Actual founder request and working target/stage; owner and round ID.
- Current action authority: research, initial nonbinding contact, channels/identities, follow-ups, spending and other reserved actions; exclusions, stops and expiry.
- Whether authority is new, shared with a predecessor or an explicit replacement; consumed/uncertain attempts across the applicable envelope.
- Existing buyers/exchanges, active other-owner pursuits, familiar search areas and prior exposure.
- A flexible discovery approach, actual hard resource limits, and the next ready action.

When the founder asks for a quick Desk reply check before scouting, run the one-shot check in `deal-desk-watchers` and report its observed result and coverage promptly, without waiting for scouting. Keep it separate from acquisition: no implicit follow-up, reenrollment, or watcher restart, and no new CONTACTED credit for inspecting existing threads.

Respect the current operator-defined channel exclusions in goals/GOAL_1/OPERATING_CONSTRAINTS.md. A template or old channel grant does not authorize use of an excluded platform.

### 2.1 Recovery after interruption (provider limit, runtime halt, session compaction)

Read the current handoff and work record, then the latest operative checkpoint they identify. Reconcile its source dates and next action with newer receipts and current founder instructions; mark superseded guidance explicitly. Screening records describe substance, while the versioned task owns lifecycle. Resume the first unfinished step only after refreshing relevant authority, stop/expiry, ownership, dedupe and time-sensitive intake.

For acquisition, inspect any existing reply-check artifact and its coverage, then perform a fresh check only when requested/authorized or needed at the applicable gate. Research-only recovery does not imply an inbox check. Inspect dossier coverage read-only when relevant; a generated human view can lag the database, and a database stage label can itself overstate qualification. Do not regenerate views, repair rows or rearm monitoring from a recovery note alone.

If the founder asks to pause now and continue later without cancelling the round, transition the task to `waiting` with the version-checked `goal_work.py update`, save the current observed checkpoint/next action, and mark any older checkpoint's conflicting next action as superseded. Keep the round incomplete and preserve its unmet target. State explicitly that the ended session's authority is not renewed by the note and that no unattended continuation remains unless independently verified. On a future direct continuation request, refresh authority/stop/dedupe and move through the work-record lifecycle before acting; never revive `stopped`, `revoked`, or `expired` work from historical notes.

**Pitfall**: Do not re-run screening or reply checks that are already complete and current. The screening checkpoint and reply check artifact are evidence of work done; re-doing them wastes capacity and creates duplicate artifacts. Verify timestamps and coverage before deciding to re-run.

## 3. Explore flexibly: familiar opportunities plus new horizons

Pursue suitable familiar demand while deliberately looking beyond the current habitual frame. The following are thinking prompts, not mandatory lanes, sequential gates or a fixed allocation:

- **Known needs:** who already pays for an outcome the project could deliver or coordinate truthfully?
- **Different industries/populations:** whose burdens, transactions and operating constraints have not been seriously examined before? Start with their situation, not the founder's background or a list of AI jobs.
- **Different value mechanisms:** could continuity, verification, coordination, aggregation, timing, translation between systems, exception handling or a different allocation of work make an exchange possible or more valuable? Compare with ordinary human/native-tool substitutes.
- **Emergent or invented niches:** what unpriced loss, fragmented need, newly feasible service, overlooked beneficiary or missing market relationship might support a new purchasing unit? An apparently wild idea is allowed; precedent, a recognized profession or an already-visible job listing is not required to investigate it.

These examples are not the boundary of imagination. Expand, combine or abandon frames as observations warrant. Do not merely carry the same 'write content/build automation/sell a QA module' offer into another industry and call that a new economic mechanism. Such an offer can still be a good deal; label the kind of expansion honestly.

For a speculative niche, make a compact hypothesis: observed friction; beneficiary; plausible payer and authorizer (or unknown); proposed changed outcome and exchange; why it could become valuable now; strongest substitute; obtainable inputs/resources; costs/rights/risks; and the cheapest observation that could refute it. Seek proportionate public evidence or an authorized demand-validation conversation before building. Do not demand proven willingness to pay merely to explore, and do not call an imagined market validated demand. Do not contact someone or publish a category solely because the idea is exciting; contact remains subject to its actual grant and route.

Make the expansion effort substantive before closing, even if easy familiar contacts fill the counter early. Record the investigated problem/source, the assumption or frame it challenged, what was learned and what changed or why it was rejected. A negative result can satisfy the exploration obligation; it cannot satisfy the pipeline count. Do not invent exotic language to disguise shallow research.

Compare prior research before claiming 'never explored'. Distinguish a new buyer, channel, deeper read, industry and economic mechanism. Say 'newly examined in depth' or 'no prior exposure found in the records checked' when that is all the evidence supports. A bounded absence search is not proof of no exposure anywhere.

### 3.1 Consolidate evidence from authorized research delegates

Delegation is optional and subject to the actual task authority. When it is used, pass the canonical goal identity/revision/hash, precise question, current limits, prior-exposure context, acceptance and disjoint artifact targets. Each child owns a separate citation ledger and returns captures, source/quote mapping, hashes, read scopes and verification limits. Leave parent capacity for verification and synthesis.

The parent first checks that captures exist and inspects their source/read-scope metadata. Register selected URLs in the parent ledger, use the returned parent IDs for quote checks against the actual capture bytes, and compare hashes. Inspect whether each decisive source supports the claim; a child's PASS, a matching quote or a child-authored hash does not independently establish source authenticity or entailment. Recover incomplete extraction when material, retaining both versions. Consolidate verified evidence and add its pointers before the structural completion check. That check does not replace substantive review or close another owner's work.

## 4. Qualify without shrinking imagination to present resources

Use the buyer-demand and pitch workflows in `economic-exploration`, including its linked qualification reference for decisive intake, scope and payment checks. Explore across lawful sectors, project sizes, durations and economic forms; do not impose a familiar-role, small-budget or quick-cash ceiling.

For a candidate worth pursuing, identify the actual purchased outcome, buyer/payer/authorizer, decisive source and current status, concrete offer, price/currency or disclosed hypothesis, acceptance, substitute, access/AI/data rights, likely delivery arrangement and all-in costs/uncertainty. Distinguish a whole procurement budget from a smaller component fee and a seller price from buyer willingness to pay. Never invent expertise, samples, tests, available partners or founder labor. Before any outreach, audit every factual assertion and first-person claim in the exact payload against source evidence or confirmed profile context; do not invent prior publications, credentials, references, contacts, access, interviews, results, budgets, adoption dates, or human authorship. Disclose the actual AI/human arrangement and capability limits. A buyer's listed rate is not permission to promise a human deliverable or to claim eligibility.

Treat resources as a network, not only this device. Separate verified available, potentially obtainable and unknown. If a Go/No-Go turns on capability, capital or specialist help, follow G1's founder/designated-collaborator consultation rule; mark pending consultation rather than inventing it or issuing an automatic permanent No-Go. Continue independent ready candidates while that dependency is pending.

Ideas can stay speculative while useful. Only promote them into counted pipeline when they pass the declared evidence gate. Conversely, do not require the buyer to have advertised the exact seller-invented package when an authorized, relevant offer can truthfully test that purchasing unit.

For asset- or rights-based income, separate the asset owner's rent/yield, any introducer reward, and the project's actual fee. Verify a consenting rights-holder, the reward's true trigger and the additional contribution someone would pay for; a public operator that already evaluates, permits and installs for the owner may be a strong free substitute. Do not turn owner compensation into project revenue or assume a coordinate/lead list creates transferable rights. Preserve conflicting reward amounts and blocked intake as unresolved gates rather than choosing the attractive figure.

### 4.1 Verify decisive sources before qualification

For the strongest candidate, inspect the primary intake and current terms before treating the opportunity as qualified. Cross-check advertised rates against applicable contributor, procurement, and legal terms; an unresolved payment contradiction blocks qualification until clarified. Confirm the route actually admits the proposed paid unit: editorial intake, guest-post/service sales, a procurement clarification mailbox, and an application form are not interchangeable. Check AI/manual-authorship rules, human-review requirements, location eligibility, currency, payment trigger/rail/fees, and whether intake is currently open. Record the decisive source and unresolved gates; search snippets or a successful page fetch alone do not establish fit. Permission to use AI tools does not establish AI-agent authorship eligibility or reviewer availability.

Before paraphrasing a legal, protocol or platform requirement, inspect both the source's authority disclaimer and the exact participation route. A document hosted by a regulator may be nonbinding and expressly not its official position; KYC, bonding or fees in one pool's onboarding do not automatically apply to every route. Describe a vendor's public service offering as an offering, not proof of completed sales or buyer demand for the project.

In service/reward ecosystems, distinguish selling an input, buying an accepted outcome and administering a competition before assigning a payer. Compare against the native product; agent-friendly access is not a competitive advantage. Separate payout denomination, subsidy, reward-budget funding and actual net receipts. Preserve conflicting versions from the same URL and reconcile effective dates against decisive sources; merged documentation does not prove deployed accounting. Offline replay, shadow integration, staging and production have different possible effects and authority requirements.

### 4.2 Prove what is offered, not a fictional role

Load `economic-exploration` and apply Section 7, “Capability and offer integrity,” in its linked Buyer-demand qualification reference before an offer is send-ready. Record purchased output, actual AI/human role, load-bearing tasks, demonstrated versus untested capability, verified versus potential resources and a proportionate next test. Keep admission separate from ability. Audit every material factual/first-person claim and commitment, including subject/signature/contact details, to a source or confirmed authority/resource basis; mark plans as plans. Fluent prose, AI disclosure and listed pay do not establish delivery. A smaller analysis scope is a new offer, not the original reporting role silently satisfied.

Keep this compact in the existing packet. Do not require a full unpaid assignment for an admitted nonbinding inquiry, invent collaborators, borrow founder labor, or turn current gaps into permanent sector exclusions. Preserve any applicable operator platform exclusion.

## 5. Count new pipeline entries consistently

Before quoting a prospect total from an earlier checkpoint, reconcile the enumerated source entries against the stated total, dedupe by buyer/exchange, and resolve omissions or mismatches. Do not repeat a stale count as verified or treat it as an outreach quota.

Default CONTACTED requires ALL of the following:

1. A new, distinct buyer/exchange not already counted in Deal Desk, earlier rounds or another owner's pursuit. Same industry is fine. Cross-posts, several tasks in one campaign, multiple addressees and repeated offers do not manufacture extra deals. Do not recycle an old buyer as new; any genuinely separate repeat-buyer exchange needs explicit treatment under the live round definition, never silent recounting.
2. Source-grounded current commercial demand for the relevant outcome, a truthful substantive bounded offer, and a price/currency or appropriate disclosed pricing basis. A paid brief may support a narrower seller hypothesis without proving that exact package is commissioned. For an invented niche, record exploration separately until commercial evidence clears the same gate; pure speculation is not a counted deal.
3. A contact route and exact action admitted by the current grant and the recipient/platform's applicable intake rules. A questions mailbox is not automatically a formal proposal inbox. Record a scope-purchase question as such, not as a qualified prime bid. Do not impose 'email only' or 'public tender only' if other authorized routes are usable.
4. Actual initial substantive contact, not a draft, pending preview, eligibility-only inquiry, speculative build or a delegate's claim of sending.
5. Read-back evidence of the exact external effect and reconciliation of known delivery failures. A matching Sent artifact verifies storage in that channel, not delivery to the buyer's inbox, reading or agreement. A known hard bounce does not count. Preserve unknown transmission outcomes and do not replay them blindly.

Use distinct stages: discovered/hypothesis, qualified, CONTACTED, replied, assented/committed, funded, delivered/accepted, settled. Three CONTACTED is neither three signed deals nor revenue. Keep contingent awards, supplier listings and platform activity distinct from direct buyer demand. Freeze this definition before counting; do not weaken it to fill the last slot.

## 6. Execute until the outcome, not until a planning tranche ends

For acquisition rounds, iterate one useful prospect packet at a time: investigate -> qualify -> prepare exact offer -> review decision-critical claims/scope -> perform the permitted initial contact -> verify -> update the count and checkpoint. Exercise ordinary in-scope autonomy; do not return a research-only report while useful authorized execution remains. For an explicitly research-stage round, converge instead on inspected sources, concrete contribution packets and a usable synthesis; the contact loop below does not create an acquisition obligation.

After each research batch, adjudicate the strongest candidate before opening another broad search. Check its cheapest decisive gate first: current intake, exact permitted route, hard location/AI/manual-work conditions, and whether the proposed purchasing unit can truthfully be raised there. If it survives, resolve its next missing fact and prepare the exact payload; if it fails, retain the reason and move on. Do not accumulate partially read RFPs and speculative prices while postponing every candidate's admission decision. This is a convergence rule, not permission to lower qualification or force a contact.

Protect capacity for the entire acquisition loop, including source recovery, exact-payload review, external-effect readback and the durable handoff. Once a candidate has a frozen substantive offer with source and route evidence and is ready for required independent review, dispatch that exact packet before starting another broad search. If a reviewer is already running and results arrive only between turns, finish bounded parent-owned preparation and checkpoint for delivery; do not spend the review window on more discovery or wait to assemble a full batch. If a material gate blocks review or sending, record that gate and switch to the strongest actionable candidate; a ready-for-review draft is not permission to send.

After compaction, recover from the current round checkpoint, saved sources and intents, and any attempt/readback markers. Refresh live authority, owner, dedupe and time-sensitive intake at the applicable gate, then resume the first unfinished step; repeat broader orientation or retrieval only when a required fact is missing or stale. This keeps review and verification capacity from being consumed by work that already has usable evidence.

Do not let one silent buyer, one failed source, a scout's self-selected retrieval cap, completion of a fan-out or the end of a self-imposed search tranche terminate the round. Adapt sources, populations, methods or resource allocations within real limits and continue. Do not spend every research allowance mechanically once a ready offer exists. Do not replace commercial progress with elaborate infrastructure, generic demos or unpaid completion of a buyer assignment.

Use parallel scouts only when it helps: give them meaningfully different populations or economic questions, the exact G1 brief/revision/hash, the current round's actual acceptance contract (ordinary acquisition obligations or the founder's explicit override), prior-exposure/dedupe context, current exclusions/authority/budgets, exact deliverable and disjoint artifact ownership. Size each child assignment to leave parent capacity for decisive-source inspection, any required probe rerun, synthesis and final artifact checks; a long research report is not the acceptance unit. Return compact source-to-claim packets with exact capture paths and read scopes, and pass shared orientation once in the handoff rather than asking children to rediscover the full project history. Treat child planning bounds as coordination choices, not new founder limits or proof the parent's result is complete. Copy the canonical export rather than retyping a near-equivalent brief; a source hash does not make altered wording exact. Reserve a usable review path before occupying all child capacity with discovery when independent exact-payload review is required; stagger scouts or use returned capacity for review instead of letting a ready offer wait behind more research. If results return only between turns, keep a parent-owned acquisition lane independent of the fan-out and yield at a useful bounded parent checkpoint so results can be delivered; do not consume the whole live window waiting indirectly through unrelated searches. Such a yield is coordination with the round still incomplete, not proof of unattended continuation. Do not make all scout results or a full shortlist a prerequisite for acting on a ready offer. The parent inspects findings, reconciles identities and owns contact, counting and closure; authenticated access and external writes retain one clear owner.

Before each external effect, reread live stop/owner/authority/expiry, payload and attempt state. Freeze the exact payload; verify recipient, route, all fields/body, price, source claims, identity disclosure and policy fit against that frozen copy. Complete the required independent review of the exact final payload before transmission; a draft that has not passed is not send-ready. Respect no-follow-up, channel, privacy, spending and publication limits. Record uncertain effects before any reconciliation; never automatically resend. If an externally sent payload is later found materially false, misrepresentative, or otherwise invalid, immediately stop acquisition, preserve the exact attempt and readback evidence, do not count it toward CONTACTED, and do not independently send a correction or follow-up when the grant forbids follow-ups; escalate for a fresh human decision. Do not erase or relabel the attempt as qualified to make the round appear complete. Unknown costs are not zero, and free access is not free acquisition.

For an admitted public contact form, freeze every named field plus the actual linked action and applicable author/site/privacy terms. Compare the entire DOM/FormData value set against the reviewed intent immediately before submission: an input helper can silently drop textarea paragraph newlines even when the visible words look correct. Fail closed on any mismatch and correct/recheck without submitting. Preserve a durable one-attempt marker before clicking. A locally generated thank-you banner alone is not server evidence; correlate the single exact outgoing field set and endpoint with its actual server response, then read back the same transaction/confirmation without replay. Label this as verified submission transaction only, not persistent exact-body storage, buyer inbox delivery or assent, unless a real server receipt/readback proves those stronger claims. Never fabricate a remote record/thread ID when the endpoint supplies none; retain the actual endpoint, observed timestamps and receipt boundary in the self-contained dossier.

Real operator stop/revocation, safety/legal boundaries, exhausted actual budgets, inaccessible execution or a genuine unresolved permission/resource dependency can require a pause below target. Preserve the shortfall and exact resumption dependency; do not invent success or evade the boundary. When runtime forces finalization, distinguish the actual halt from avoidable orientation/search overhead that left acquisition unfinished; record both without treating a complete research checkpoint as fulfillment of the round. Do not call an ordinary dead end a global blocker while another permitted ready path exists.

If work must survive a turn/session or an external wait, use the `hermes-agent` authorized-continuation procedure and relevant references. A saved skill, task, child or open app does not establish unattended execution. This SOP alone does not arm a watcher/schedule or authorize restarting STOPPED/REVOKED/EXPIRED work. Save current state without promising an unverified continuation route.

## 7. Handoff and closeout

Keep exploration learning separate from deal admission. Preserve original private evidence, index retained episodes through the economics entrypoint, and distill corrections and changed choices with source/review limits. Uncontacted hypotheses remain knowledge; qualifying contacts require supported dossier admission. Preserve historical invalid/consumed attempts and incomplete task states. Indexing is not full historical review or automatic future recall, and organizing knowledge does not authorize reconciliation, sending or lifecycle changes.

After each verified contact, synchronize the existing pipeline/Deal Desk record and checkpoint with source, offer, contact type, exact receipt, current stage, owner, attempt consumption, unresolved gates and next action. Use the existing supported write path; if unavailable, save a precise handoff and report the integration gap instead of claiming the desk was updated. Do not alter an unrelated owner's deal or reactivate monitoring implicitly. Preserve private account evidence outside Git.

Close against the acceptance contract fixed at admission. For a founder-designated research-only or mission-first round, report the supported contribution hypotheses, strongest next test, actual coverage and verification limits; do not import the acquisition numerical target or manufacture an outreach deficit. Keep source/probe review pending if it is unfinished, even when a useful synthesis has been saved.

For ordinary acquisition rounds, close only when both the numerical target and genuine horizon-expansion effort are satisfied, or report an explicit below-target pause/blocker. The compact final report states:

- Target, actual distinct new CONTACTED entries, any additional entries, and the evidence boundary.
- Buyer, industry, proposed paid value, price/status and next gate for each counted entry.
- What was actually explored beyond familiar industries AND value-creation assumptions; evidence, depth, negative results and honest prior-exposure labels. Do not force a novel deal into the outcome.
- Remaining speculative niche hypotheses separately from buyer pipeline; no idea-count inflation.
- Unknown costs/labor, actual measured outcomes, dependencies and stop/continuation state. Never sum incompatible currencies as revenue or treat quotes as settlement.

Keep the result easy to audit, not a performance of creativity. Use [the acceptance scenarios](references/acceptance-scenarios.md) to check the interpretation when maintaining or applying this SOP. Installing it is not proof that a future round loaded or obeyed it.
