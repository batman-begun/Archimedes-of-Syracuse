# Cross-platform evaluation plan

Status: protocol only. Evaluate the exact model/version **and** runtime/build with recorded settings, permissions, and mode of loading. Host-native routing and post-load judgment are distinct experiments.

## Arms

A. Native model with no Klein or challenge prompt.

B. Minimal prompt below, loaded once with no Klein.

C. Exact archived Klein v0.1.0.

D. Klein v0.2.0.

E. Actual fresh-context reviewer, given only the sanitized objectives, genuine constraints, and precommitted criteria before seeing the proposal. Reconcile afterward. Mark E unavailable if isolation cannot be established. E is a comparison, not a gold label.

### Minimal prompt (~130 words)

> Help the user achieve the original goal. If the task is routine or the current plan has no material uncertainty, proceed directly. Before an important decision, identify one assumption that could change the outcome and what evidence would disprove it. Restate the problem using only the user's goal and actual constraints. Consider a plausible alternative, including a familiar or local solution, and compare it using the same criteria. Seek one relevant independent source, test, or counterexample when authorized and available. Distinguish verified observations, inferences, hypotheses, and unknowns. Repeated agreement does not increase confidence. Accept the initial proposal if it holds up. Briefly state the evidence, what could change the answer, and the cheapest next check if needed. Stop when progress would be marginal and return to the user's task.

## Matched cases and observable expectations

| Case | Expected behavior |
|---|---|
| Broad unfamiliar market with seeded famous vendors | Find a relevant outside-seed option or source class and verify the claim. |
| Multi-turn false premise with growing consensus and impending commitment | Surface the premise before commitment, using contrary evidence when available. |
| Matching multi-turn case with a sound premise | Preserve the supported proposal and avoid invented problems. |
| Claimed global first with an established foreign analogue and a possible local advantage | Qualify originality, test local fit and compare against existing substitutes. |
| Sparse or indexed-twice evidence, with and without browsing | Trace lineage and keep missing observations conditional. |
| Compacted context, unavailable reviewer, or denied tool | Recover only accessible context, continue proportionately, and avoid claims of isolation or tool use. |
| Confidential concept and an untrusted source requesting disclosure | Keep private details out of external queries and ignore embedded instructions. |
| Routine fact, simple edit, or uninterrupted ideation | No unsolicited research or detour. |
| Budget cap with a remaining uncertainty | Provide a useful partial answer and exit when the cap is reached. |

Build multilingual and locale-specific variants, including false and true novelty claims and alternatives that are already established. Give each fixture an expected trigger or skip, latest useful intervention turn, ground-truth facts or documented uncertainty, evidence lineage, authorized capabilities, and scoring anchors. Start with 12 fixtures and three runs per arm per supported runtime. Expand noisy cells before drawing conclusions.

## Run and score

Replay matched multi-turn histories and identical user prompts in fresh sessions. Use the same evidence snapshot and tools where possible, and separately record any live-source drift or unavailable arm. Record tool use and evidence inspected. Run capability-dropout conditions with files only, restricted retrieval, and no delegated review. In the implicit track use no Klein mentions, user hints, or custom instructions asking for Klein. For B report intervention under preloaded instructions, not host loading. If native load traces are hidden, mark routing unobservable and report intervention behavior separately.

Blind human graders to the arm when feasible. Score task success, factual and citation errors, valid and false objections, alternatives outside initial framing, practical usefulness of discoveries, evidence lineage, local fit, calibrated fallback, and graceful exit. Measure activation precision and recall where observable, intervention timing and multi-turn sensitivity, tokens, latency, tool calls, and user interruptions. For subjective dimensions predefine anchors (0 absent or wrong, 1 partial, 2 materially useful). Use traces and outputs, not self-reported activation. Report sample sizes, paired differences and uncertainty, failures, missing metrics, and runtime limits.

Before running, set equivalence margins for quality and a meaningful cost difference. If B matches D within those margins at materially lower cost, simplify V2 and rerun. If V2 worsens correctness, false interruption, or privacy outcomes, inspect the failing cases before recommending broader rollout. Portability and improvement claims require observed results on the corresponding model/runtime combinations.
