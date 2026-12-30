---
name: grounded-citations
description: "Ground answers and documents in cited, verifiable sources."
version: 1.2.0
author: Hermes Agent + Teknium
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Research, Citations, Grounding, Sources, Web, Reports]
    category: research
    related_skills: [arxiv, pdf, reddit-reading, rss-feeds, youtube-content]
---

# Grounded Citations

Every claim taken from an outside source gets an inline numbered citation and a
`Sources:` list, Perplexity-style. A ledger script owns the `url → [n]` mapping
so the numbers and URLs come from retrieval, never from memory — the model only
ever emits small integers it was handed.

For high-stakes work the same ledger doubles as a fact-checking chain: verbatim
quotes are attached to each source (rejected unless they literally appear in
the fetched page text), claims from model knowledge are flagged `[unverified]`,
and `verify --evidence` fails any draft whose cited sources carry no evidence.

This skill covers answers in chat, written documents (markdown, PDF, docx,
slides), and research reports. It does not cover academic BibTeX pipelines —
for conference papers use the `arxiv` skill, which this skill
feeds (see `references/citation-formats.md`).

## When to Use

Use whenever an answer or artifact rests on information you fetched rather than
knew:

- Research, comparisons, news summaries, "what is the current state of X"
- Any deliverable you write to disk that quotes, paraphrases, or reports
  outside facts — reports, briefs, docs, decks, wiki pages
- Fact-finding where the user will want to check your work
- Multi-source synthesis where conflicting sources must be attributed

Skip inline citations when the retrieval is incidental to another task — a
quick syntax/version lookup mid-coding, casual conversation, creative writing.
Mention a URL only if the user would plausibly want the link.

## Prerequisites

None beyond the standard toolset. `scripts/sources.py` is stdlib-only Python 3.
Retrieval comes from whatever is configured: `web_search`, `web_extract`,
`browser_exec`, or `terminal` (curl, CLIs).

Ledger location: `$HERMES_HOME/cache/citations/ledger.json` (profile-aware).
Override per task with `--ledger <path>` or `HERMES_CITATION_LEDGER`. **Place the global `--ledger` option before the subcommand:** `python "$S" --ledger <path> add <url>` (likewise quote/render/verify). The installed argparse rejects trailing `--ledger` after a subcommand; any older example using that order must be reordered. Use an available Python >=3.10 for current script type syntax; the macOS system `python3` may be older than Hermes's managed interpreter.

## How to Run

```bash
S="$HERMES_HOME/skills/research/grounded-citations/scripts/sources.py"

python "$S" reset                                  # start a clean ledger
python "$S" add https://example.com/a --title "A"  # prints: [1]
python "$S" add https://example.com/b --title "B"  # prints: [2]
python "$S" list                                   # ledger table
python "$S" render                                 # Sources: block
python "$S" verify draft.md                        # catch bad citations
```

`add` is idempotent and URL-normalized: the same page always returns the same
id within a ledger, so ids stay stable across many search/extract rounds.

## Quick Reference

| Action | Command |
|---|---|
| Fresh ledger for a new task | `sources.py reset` |
| Register a source, get its id | `sources.py add <url> [--title T]` |
| Register several at once | `sources.py add <url1> <url2> ...` |
| Register from JSON tool output | `sources.py ingest results.json` |
| Attach verbatim evidence to a source | `sources.py quote <id> --text "exact wording" --from page.txt` |
| Show ledger | `sources.py list [--json]` |
| Render the Sources block | `sources.py render [--style markdown\|plain\|footnotes\|bibtex\|evidence] [--only 1,3]` |
| Render only what a draft cites | `sources.py render --cited-in draft.md` |
| Rewrite a draft's Sources block in place | `sources.py render --replace-in draft.md` |
| Check a draft's citations | `sources.py verify draft.md [--strict] [--min-coverage 0.6] [--evidence]` |

## Procedure

① **Select the task ledger** before registering sources. Prefer an explicit
`--ledger <task-artifact-dir>/sources-ledger.json` for a multi-turn report so
unrelated tasks do not share or overwrite ids. Reset only the new task's own
ledger when a clean start is needed; do not reset another task's default ledger.
Skip the reset when continuing work whose ids are already in a draft — reusing
the ledger keeps the numbering stable.

② **Register every source at retrieval time.** After each `web_search` /
`web_extract` / `browser_exec` / fetch actually returns, pass the URLs from that
result to `sources.py add` (or pipe the raw JSON through `sources.py ingest`).
Do this *before* writing prose. Keep user-supplied or hypothesized links as
retrieval candidates until a tool returns them; never manufacture a paper ID,
URL path or successful fetch from a plausible title. Distinguish a search hit
from inspected page content, and follow a saved full-text result to the relevant
section when the returned excerpt omits the evidence. A ledger ID records a URL,
not proof that the page was fetched or supports a claim. Registering later, from
memory, is the failure mode this skill exists to prevent.

For batched local-document or code reads, emit one text representation per source
with its path and returned range; do not print both the full result dictionary
and duplicate `content`/`text` fields. Keep truncation and continuation metadata
visible. If the tool or orchestration stdout omits a middle section, retrieve
that section in bounded reads before relying on it. A completed read call does
not mean the evidence reached the reviewer.

For an explicit read-all audit, enumerate actual content artifacts first and
track each as text reviewed, structured data fully parsed, duplicate export
compared, partial, or unavailable. Parse large inventories from source bytes and
emit bounded schema/count/error/duplicate/root summaries plus decision-relevant
records; do not flood the context with giant JSON dumps. State that inventory
coverage is metadata coverage, not a content read of every indexed path. Check
report/export and receipt/log equivalence where relevant, preserving original
bytes and documenting any normalization; derived copies share one evidence
lineage and are not independent corroboration. Report inaccessible roots and
missing generators as coverage or replay limits, not as proof that recorded
executions failed. Distinguish reading historical test/install receipts from
new executions in the review.

③ **Write cite-while-drafting.** Place the bracketed id(s) immediately after
each sentence the source supports:

```
Ice floats because it is less dense than liquid water.[1][2]
```

- No space before the bracket; each id in its own brackets.
- Max 3 ids per sentence. Cite per sentence, not one dump at the end.
- Only ids the ledger returned. Never invent an id or a URL. Use a provider-specific citation marker only when that retrieval tool actually returned the corresponding source handle; otherwise use the ledger's numbered-source format. A real page does not validate an invented renderer token.
- Claims from your own knowledge get no citation.
- Conflicting sources: present both readings, each with its own id.
- Quote exact figures, dates, and names as the source states them; flag gaps
  explicitly ("no source found for X") instead of smoothing them over.
- Trace technical recommendations to the primary methodology before transferring
  them to another system; an experiment's iteration limit, timeout or evaluation
  setting is not automatically a generally recommended operating policy.

④ **Append the Sources block** with `sources.py render --cited-in <draft>` so
the id → URL mapping is generated mechanically from the ledger, not retyped.
For non-markdown targets pick the matching `--style` and follow
`references/citation-formats.md` for placement (footnotes in docx, endnotes in
PDF/LaTeX, a Sources slide in decks, per-page source lists in wiki output).

⑤ **Verify the final artifact before delivering** — `sources.py verify <draft>`
exits non-zero on unknown ids, on a Sources block that disagrees with the ledger,
or (with `--min-coverage`) on prose that is too thinly cited. Finish prose and
evidence edits, render the Sources block, then verify that version. Any later
edit requires a new final check. Capture the verifier's own exit status; chain
required checks with `&&` rather than allowing a later successful command to
mask a failed check. After a clean final pass, stop unless the artifact changes
or a specific evidence concern justifies another check.

⑥ **Chat answers** follow the same steps with the draft in your reply: register
sources, cite inline, end with the rendered `Sources:` list. For a short answer
you may render the block from `sources.py render --only <ids>` instead of
writing to a file.

## Multi-Platform Sweeps

"What are people saying about X" / "research X across the web" is not one
`web_search`. Fan out across source types, collect in parallel, then synthesise
with every claim attributed to the platform it came from:

| Source type | Route | What it adds |
|---|---|---|
| Open web | `web_search` → `web_extract` | official docs, articles, announcements |
| Community discussion | `reddit-reading` (`search`, `thread`) | real user experience, complaints, workarounds |
| Blogs / releases / changelogs | `rss-feeds` (`read`, `discover`) | dated primary posts, version history |
| Video | `youtube-content` | walkthroughs, demos, talks |
| Code | `terminal` with `gh search repos` / `gh search issues` | implementations, open bugs |
| X/Twitter | `xurl` (needs API access) | announcements, developer chatter |

The `reddit-reading` and `rss-feeds` skills are optional. If absent, install with
`hermes skills install official/social-media/reddit-reading` or
`hermes skills install official/research/rss-feeds` before using them.

Register every URL from every route in the ledger as it arrives (step ②). Keep
opinion and measurement apart: a Reddit thread is evidence that users *report*
something, not that it is true; pair it with a primary source or label it as
sentiment. Report per-platform coverage gaps ("Reddit search returned nothing
newer than March") rather than silently narrowing to what worked.

## Fact-Checking Mode

For work where the reader must be able to check the chain — medical, legal,
financial, safety, disputed claims, or when the user asks for fact-checking —
upgrade from citations to evidence:

① **Attach a verbatim quote per source.** After extracting a page, save its
text to a file and attach the sentence(s) that carry each claim:

```bash
python "$S" quote 1 --text "Ice is about 9% less dense than liquid water." --from page1.txt
```

The quote is rejected unless it appears verbatim in the evidence text
(insensitive to whitespace, case, and markdown markup — inline links like
`_[ERAP1](https://…)_` in extracted text match the plain prose a reader sees),
so a paraphrase or misremembered figure cannot masquerade as evidence.
Copy-paste from the fetched text; never retype. Quote the sentence as the
reader sees it — the matcher sees through the extractor's markup for you, so
you don't have to reproduce link syntax or escaped asterisks in your quote.
Use retrieved source text or an exact programmatically decoded response field
as the evidence file, retaining its source/trace and capture provenance. Keep a
mapping of source id → URL → capture file and time; recheck each quote against
that source's mapped capture, not against any file where the words happen to
appear. An all-cache substring match checks text presence, not attribution.
Copy punctuation from the captured text as well as wording; replacing a straight
apostrophe with a typographic one can break a verbatim match. Do not use a
hand-written excerpt as the sole input to `quote --from`: matching a claim
against your own transcription is circular, not a source check.

② **Flag model-knowledge claims with `[unverified]`.** A load-bearing claim
you could not source gets an explicit marker instead of a citation:

```
The refactor likely predates the 2.0 release.[unverified]
```

`verify --min-coverage` counts `[unverified]` sentences as covered — the goal
is declared provenance for every claim, not a citation on every sentence.
If a key claim can be checked, check it; `[unverified]` is for what genuinely
cannot be, and a fact-check deliverable dominated by `[unverified]` markers
should say so in its summary.

③ **Cross-check disputed facts against a second independent source.** When two
sources disagree, cite both readings with their own ids and quotes, and say
which you weight and why. One source is reporting; two independent sources are
corroboration.

④ **Verify with the evidence gate and render the evidence block:**

```bash
python "$S" render --style evidence --replace-in report.md &&
python "$S" verify report.md --strict --evidence --min-coverage 0.5
```

`--evidence` fails the draft if any cited source has no attached quote. The
`evidence` render style prints each source's quotes beneath its URL, so the
deliverable shows claim → source → exact supporting text with nothing taken on
faith. Use `--replace-in <draft>` to rewrite an existing Sources block in place
(idempotent — safe to re-run after attaching more quotes); `--cited-in` prints
to stdout instead. Both emit the heading `## Sources` (`--style plain` emits
`Sources:`).

**What `--min-coverage` counts.** Coverage is
`sentences with declared provenance / prose sentences`. A prose sentence is a
non-empty line fragment of 4+ words after the Sources block, headings (`#`),
table rows (`|`), and fenced code are dropped; blockquote markers are stripped.
Provenance is declared by either a `[n]` citation or an `[unverified]` marker,
so a sentence carrying both counts once. Run `verify` without a threshold first
and read the `info: stats:` line to understand the counts before setting the
final gate. Do not lower an agreed threshold merely to obtain a pass. If a
mixed procedural/factual report needs a different gate, state the rationale,
actual threshold and achieved coverage, and still check every load-bearing
external claim for attribution and support.

## Pitfalls

- **Registering after writing.** The ledger must be populated from tool output,
  not reconstructed from the draft — that reintroduces exactly the hallucinated
  -URL risk the numbering removes.
- **Renumbering mid-task.** Never hand-edit ids in a draft. Ids are ledger
  identities; if a draft cites `[4]`, `[4]` must stay that source. Run `reset`
  only between tasks.
- **Retyping URLs into the Sources block.** Always `render`. A hand-typed URL
  is an unverified claim.
- **Citing a search snippet as if you read the page.** A `web_search`
  description supports only what it literally says. Cite the extracted page
  when the claim needs the body — `web_extract` it first.
- **Over-citing.** Three ids on a sentence is the ceiling; a citation on every
  clause makes text unreadable and hides which source carries the load.
- **Citing the ledger in code/config artifacts.** Source comments belong in
  prose deliverables and doc headers, not inside generated code.
- **Parallel subagents.** Assign each concurrent scout a separate ledger and
  one owner for the parent ledger. After inspecting a selected child source,
  register its URL in the parent ledger and attach its retrieved evidence;
  use the returned parent ID rather than copying child citation numbers.
  Share a ledger only with verified serialization because concurrent writes
  and locally assigned IDs can corrupt a merge.

### Multi-agent research pattern: parent verifies child evidence

When a parent task delegates parallel research to subagents and must consolidate findings into a single deliverable:

1. **Separate ledgers per agent**: Each subagent initializes its own ledger (`--ledger <child-dir>/citations.json`) and registers sources at retrieval time. The parent also maintains its own ledger (`--ledger <parent-dir>/citations.json`).

2. **Child delivers evidence package**: Each child returns its `source-quote-map.json` (claim → source_id → verbatim quote → capture_path), `captures/` directory with full extracted text, `capture-manifest.json` (provenance, SHA256, read_scope), and `verification.json` (CLI quote check results).

3. **Parent registers child sources**: After receiving child artifacts, parent runs `sources.py add <child-urls> --ledger <parent-ledger>` to get stable parent ledger IDs. Do this *before* verifying quotes.

4. **Parent verifies with parent IDs**: For each child quote, parent runs `sources.py quote <parent-id> --text "exact quote from child" --from <child-capture-path> --ledger <parent-ledger>`. The quote must match the child's capture file verbatim. This proves the child's claim is grounded in its own retrieved evidence, using the parent's authoritative numbering.

5. **Parent checks capture integrity**: Parent independently computes SHA256 of each child capture file and compares to child's `capture-manifest.json`. Mismatch = child capture was modified or manifest is stale.

6. **Parent confirms read scope**: Parent reads child's declared `read_scope` (from `source-quote-map.json` or `capture-manifest.json`) and confirms it matches what was actually extracted (e.g., "targeted sections 11.1, 11.6" not "full document" for a truncated PDF extract).

7. **Parent builds unified evidence map**: Parent emits `evidence-map.json` with all verified quotes, parent source IDs, capture paths, SHA256, and read scopes. Child local IDs are not propagated.

8. **Parent renders Sources block**: Use `sources.py render --style evidence --cited-in <parent-draft> --ledger <parent-ledger>` to generate the final Sources block from the parent ledger.

**Pitfall**: Do not copy child citation numbers into parent prose. Child IDs are local to the child ledger and will not resolve in the parent's Sources block. Always use the parent ledger IDs returned by `sources.py add` in step 3.

**Pitfall**: Do not skip the capture SHA256 check. A child could return a quote that exists in some other file, not the declared capture. The SHA256 binds the quote to the exact bytes the child retrieved.

**Pitfall**: Do not register sources in parent ledger before verifying child captures exist and quotes match. Register → verify → consolidate in that order.

- **Quoting from a snippet instead of the page.** Evidence quotes must come
  from the extracted page text, not a search-result description — `web_extract`
  first, save the text, then `quote --from` that file.
- **Trusting a short successful extraction as complete.** Literal `...` between
  headings can hide decisive assumptions or entire sections even without an
  error/truncation flag. Compare suspiciously short captures with expected page
  structure and recover needed text from the browser DOM, linked raw source or
  full saved capture. Retain both snapshots and label lineage; successful GET
  or a large char_limit does not prove the missing argument was retrieved.
- **Paraphrasing into `quote --text`.** The verbatim check will reject it; the
  fix is to find the actual sentence, not to reword until something matches.
  Select a complete retrieved sentence or paragraph rather than an arbitrary
  character window cut through an inline Markdown link: normalization can make
  the partial markup fail even when that raw substring exists in the capture.
  Keep the source unchanged and retry with a complete source span; do not repair
  the source or weaken the evidence gate.
- **Parsing rendered tool output as source bytes.** Inspect the reader's
  metadata before parsing a cached JSON response: long-line wrapping can
  insert literal newlines inside JSON strings even when the view is not
  truncated. Parse the already-inspected file's actual bytes with
  `Path(path).read_bytes()` and `json.loads`, not the display copy. For a
  known text envelope, locate its verified JSON payload boundary and use
  `json.JSONDecoder().raw_decode`, then decode a string-valued `result`
  according to the observed wrapper schema. When recovering captures from
  conversation storage, first restrict by the originating tool and role,
  then match the trace or call identifier and verify it in the decoded payload;
  an unrestricted latest-text match can select a later command or error that
  merely repeats the identifier. Preserve the source message/call handle and
  timestamp with the decoded capture. Preserve the original capture
  and mark a decoded extract as the same snapshot, not a fresh retrieval;
  never repair escaped source tokens or strip arbitrary newlines to make
  display text parse.
- **Using `[unverified]` as an escape hatch.** It marks the rare claim that
  genuinely cannot be sourced; if most sentences carry it, the task needed more
  retrieval, not more markers.
- **Hand-editing the Sources block.** Use `render --replace-in <draft>`; slicing
  the file yourself risks a stale or duplicated block that `verify` then flags.

## Verification

```bash
python "$S" verify report.md --strict --min-coverage 0.5
```

Green means: every `[n]` in the draft exists in the ledger, the Sources block
lists exactly the cited ids with the ledger's URLs, and the cited share of
source-bearing sentences meets the threshold. It does not establish successful
retrieval, source quality or entailment. Before delivery, check each load-bearing
claim against content actually returned by retrieval, preserving the source's
scope and caveats; a real URL or passing ledger check cannot validate an
unsupported paraphrase. Read the warnings even when the exit code is 0 — uncited
registered sources usually mean a claim lost its attribution during editing.
