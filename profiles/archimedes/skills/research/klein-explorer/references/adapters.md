# Portable adapters

The source of truth is [the core skill](../SKILL.md). Adapters concern loading, capability mapping, and permissions. Keep behavior and evidence rules in the core. Product names here identify setup paths to verify for the installed runtime, not compatibility claims.

| Environment | Setup and activation | Fallback |
|---|---|---|
| ChatGPT or Codex with Klein installed | Use the packaged skill as-is. Frontmatter is the implicit-routing hint. Explicit selection works where the host offers it. | If implicit routing is unavailable or fails, select the skill or supply the core in the conversation. |
| Claude or Claude Code, Gemini CLI, Grok Build, or another harness with verified Agent Skills support | Copy the whole `skills/klein-explorer/` folder into the host's configured skill location or use its skill importer. Preserve `SKILL.md` and sibling references. Honor host discovery, consent, and invocation rules. | Check that the host lists and can load Klein. If it cannot, use the prompt or file path below. |
| Gemini Gem, Grok consumer chat, or another custom-instruction surface | Where supported, put the core body in instructions and attach relevant references. The entry gate applies after instructions are loaded. Keep each optional file's name. | Paste the core in the current chat when persistent instructions or files are unavailable. |
| Plain chat or custom harness without skill loading | Put the body of `SKILL.md` in an authorized instruction slot or paste it in the conversation before the task. | Use the self-contained core even if the references cannot be loaded. |

Map native web search or an available semantic index (for example, Exa) to discovery, direct fetch or an available reader (for example, Firecrawl) to retrieval, and a browser to observation where permitted. Repositories, paper indexes, and supplied artifacts are evidence sources. No particular connector is required. If there is no safe read channel, use supplied material and state decision-critical uncertainty.

Only use delegated review when both permission and context isolation are verified. Check what input is visible to a reviewer and avoid sending the original conversation or unpublished proposal. Same-chat perspective switching is the fallback. Record the actual capabilities used when evaluation requires it.

Verify an adapter with one explicit load, one implicit opportunity, one routine negative case, and one missing-capability case. For prompt-only installs, evaluate the decision to intervene after the core is loaded. For native discovery, evaluate whether loading happened before the decision. Report those separately. A settings acknowledgment or skill marker is insufficient evidence. See [evaluation](evaluation.md).
