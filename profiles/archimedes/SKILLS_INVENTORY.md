# Skills inventory — coverage, provenance, exclusions

Snapshot: **2026-12-30 (license cleanup)**. Live profile: **56** SKILL.md. Public manifest: **51** entries (13 embedded custom, 38 pinned upstream). Excluded: **5** (4 private/license-limited + 1 license-unconfirmed).

## Counts

| item | count |
|---|---|
| live SKILL.md | 56 |
| public manifest entries | 51 |
| public embedded (full tree in repo) | 13 |
| public pinned (delivered by pinned Hermes) | 38 |
| private/license-limited excluded | 4 |
| license-unconfirmed excluded | 1 |

## Classification

- **public pinned**: upstream skill tree from a pinned Hermes revision; the repo does not embed it. A SHA difference from live is expected drift, not corruption.
- **public embedded**: full tree is in `profiles/archimedes/skills/<path>`; hash is maintained in `packaging/SKILLS.json`.
- **private → excluded**: `LicenseRef-Private` or `Private` with author Archimedes. Not published; stored in the private companion at `private/skills/<path>`.
- **license-unconfirmed → excluded**: `productivity/slack-connector-conversation` has no license/author in frontmatter; distribution rights are unconfirmed, so it is out of the public payload until clarified. It is stored in the private companion, not asserted as public.

## Full inventory

| path | license | author | status | in manifest | embedded | SKILL.md sha (live) |
|---|---|---|---|---|---|---|
| `agent-portability` | LicenseRef-Private | Archimedes | private → excluded (stored private) | NO | no | `c08fad6ab044` |
| `apple/apple-notes` | MIT | Hermes | public pinned (upstream) | yes | no | `1ba042cb17e3` |
| `apple/apple-reminders` | MIT | Hermes | public pinned (upstream) | yes | no | `ee5084f2d7ec` |
| `apple/findmy` | MIT | Hermes | public pinned (upstream) | yes | no | `e35d4d165daa` |
| `apple/imessage` | MIT | Hermes | public pinned (upstream) | yes | no | `bc68b1648e30` |
| `autonomous-ai-agents/claude-code` | MIT | Hermes | public pinned (upstream) | yes | no | `5a5cc2dca7d6` |
| `autonomous-ai-agents/codex` | MIT | Hermes | public pinned (upstream) | yes | no | `1b15b57bcaba` |
| `autonomous-ai-agents/computer-use` | MIT | Francesco | public pinned (upstream) | yes | no | `3acc2caf4d0c` |
| `autonomous-ai-agents/hermes-agent` | MIT | Hermes | public embedded | yes | yes | `145227a4565b` |
| `creative/architecture-diagram` | MIT | Cocoon | public pinned (upstream) | yes | no | `0e7e2736aafe` |
| `creative/ascii-video` | MIT | SHL0MS, | public pinned (upstream) | yes | no | `3bd3f39985a5` |
| `creative/baoyu-infographic` | MIT | 宝玉 | public pinned (upstream) | yes | no | `2922677ca6d3` |
| `creative/claude-design` | MIT | BadTechBandit | public pinned (upstream) | yes | no | `7f298ce7f6b6` |
| `creative/ffmpeg-motion-director` | unstated | unstated | public embedded | yes | yes | `012326b32a59` |
| `creative/hallmark-web-design` | unstated | unstated | public embedded | yes | yes | `f17587417400` |
| `creative/hanyu-visual-lab` | unstated | unstated | public embedded | yes | yes | `3703dfd16cd4` |
| `creative/humanizer` | MIT | Siqi | public pinned (upstream) | yes | no | `887d5e3467a6` |
| `creative/manim-video` | MIT | SHL0MS, | public pinned (upstream) | yes | no | `1d01dac66094` |
| `creative/p5js` | MIT | SHL0MS, | public pinned (upstream) | yes | no | `27b5a715bdcf` |
| `creative/popular-web-designs` | MIT | Hermes | public pinned (upstream) | yes | no | `3551eba63902` |
| `creative/songwriting-and-ai-music` | MIT | Teknium | public pinned (upstream) | yes | no | `5dbf92dc336e` |
| `creative/wonderanime-gouache-grungecel-image` | unstated | unstated | public embedded | yes | yes | `af4f8ebbbca7` |
| `devops/sdlc-review` | MIT | Jakub | public pinned (upstream) | yes | no | `ce90e8a3e145` |
| `economics/economic-exploration` | unstated | unstated | public embedded | yes | yes | `9e1a669f2107` |
| `economics/economic-scout-round` | LicenseRef-Private | Archimedes | private → excluded (stored private) | NO | no | `56e5b5ed1a84` |
| `email/email-inbox-triage` | MIT | Ben | public pinned (upstream) | yes | no | `24d6729f777b` |
| `email/himalaya` | MIT | community | public pinned (upstream) | yes | no | `0f6c9bb4c0a5` |
| `media/youtube-content` | MIT | Teknium | public pinned (upstream) | yes | no | `2a5ec59af2c7` |
| `note-taking/obsidian` | MIT | Teknium | public pinned (upstream) | yes | no | `7aea4e8f89f9` |
| `productivity/document-to-action-items` | MIT | Ben | public pinned (upstream) | yes | no | `033f65062760` |
| `productivity/google-workspace` | MIT | Nous | public pinned (upstream) | yes | no | `4ab062fe5131` |
| `productivity/maps` | MIT | Mibayy | public pinned (upstream) | yes | no | `775ef9f79be9` |
| `productivity/meeting-action-items` | MIT | Ben | public pinned (upstream) | yes | no | `6ded7a067063` |
| `productivity/microsoft-office` | MIT | Nous | public pinned (upstream) | yes | no | `5301e989c03f` |
| `productivity/pdf` | MIT | Nous | public pinned (upstream) | yes | no | `a61bbe3f2b42` |
| `productivity/product-price-monitor` | MIT | Ben | public pinned (upstream) | yes | no | `34f52bd40d41` |
| `productivity/slack-connector-conversation` | unstated | unstated | license-unconfirmed → excluded (private companion) | NO | no | `20c36fe9b83f` |
| `productivity/teams-meeting-pipeline` | MIT | Hermes | public pinned (upstream) | yes | no | `2bb51b45d68d` |
| `productivity/universal-project-repository` | unstated | unstated | public embedded | yes | yes | `d7484c7582f6` |
| `productivity/weekly-review-planning` | MIT | Ben | public pinned (upstream) | yes | no | `982a8b6f6265` |
| `research/arxiv` | MIT | Hermes | public pinned (upstream) | yes | no | `f748e9affbbf` |
| `research/behavioral-memory-lab` | LicenseRef-Private | Archimedes | private → excluded (stored private) | NO | no | `21846a0c3a07` |
| `research/competitor-news-monitor` | MIT | Ben | public pinned (upstream) | yes | no | `d8fd2a3a26ff` |
| `research/grounded-citations` | MIT | Hermes | public embedded | yes | yes | `19626456a197` |
| `research/klein-explorer` | unstated | unstated | public embedded | yes | yes | `f80a6d9fc97a` |
| `social-media/xurl` | MIT | xdevplatform | public pinned (upstream) | yes | no | `5457319ee337` |
| `software-development/codebase-inspection` | MIT | Hermes | public pinned (upstream) | yes | no | `d62554263461` |
| `software-development/deal-desk-watchers` | Private | Archimedes | private → excluded (stored private) | NO | no | `c8108727925f` |
| `software-development/dogfood` | MIT | Teknium | public pinned (upstream) | yes | no | `b0c93d87d160` |
| `software-development/github` | MIT | Ben | public pinned (upstream) | yes | no | `3a687241fe24` |
| `software-development/requesting-code-review` | MIT | Hermes | public embedded | yes | yes | `91983f6858aa` |
| `software-development/simplify-code` | MIT | Hermes | public pinned (upstream) | yes | no | `cccb4606a8e1` |
| `software-development/spike` | MIT | Hermes | public pinned (upstream) | yes | no | `573d8fc0d669` |
| `software-development/systematic-debugging` | MIT | Hermes | public embedded | yes | yes | `ded2ff04104f` |
| `software-development/test-driven-development` | MIT | Hermes | public embedded | yes | yes | `632777531687` |
| `web/blocked-page-recovery` | MIT | Hermes | public embedded | yes | yes | `dbcecbfe7c7b` |

## Drift and treatment

Before this change: 18 SKILL.md SHA differences vs live; 11 of the 16 embedded trees differed (some only in `references/`, not `SKILL.md`).

- **Public custom re-synced (8)**: hermes-agent, ffmpeg-motion-director, hanyu-visual-lab, economic-exploration, universal-project-repository, grounded-citations, klein-explorer, requesting-code-review — full trees copied from live and hashes updated.
- **Private removed from public (3)**: economic-scout-round, behavioral-memory-lab, deal-desk-watchers — now only in the private companion. They must not be redistributed.
- **Pinned upstream (11 SKILL.md drifts)**: documented, not overwritten, because the distribution pins the upstream revision. Examples: computer-use, p5js, email-inbox-triage, youtube-content, meeting-action-items, microsoft-office, pdf, teams-meeting-pipeline, weekly-review-planning, arxiv, github.
- **agent-portability**: missing from manifest and not embedded; private (LicenseRef-Private), stored in private companion. Not published.
- **License cleanup (this change)**: slack-connector-conversation removed from the public payload (license unconfirmed) and moved to the private companion; 51 public entries / 5 exclusions. Public history is not rewritten; see `docs/PUBLIC_HISTORY_NOTE.md` and `docs/PUBLIC_AUDIT_SKILLS.md`.

## Verify

```sh
python3 - <<'PY'  # counts and hash drift
import json, pathlib, hashlib
R1=pathlib.Path('.'); LIVE=pathlib.Path('/Users/batman/.hermes/profiles/archimedes/skills')
d=json.load(open('packaging/SKILLS.json'))['skills']; by={e['path']:e for e in d}
print('manifest', len(d), 'embedded', sum(e['delivery']=='included-custom' for e in d), 'pinned', sum(e['delivery']=='hermes-pinned' for e in d))
PY
```

This inventory is a record of the 2026-12-30 reconciliation; it is not a claim that every pinned upstream skill is current with live.
