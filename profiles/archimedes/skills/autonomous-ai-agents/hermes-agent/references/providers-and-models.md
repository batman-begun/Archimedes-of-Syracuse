# Providers & Model Aliases

Set via `hermes model` (picker) or `hermes setup`. 35+ provider profiles ship as
plugins under `plugins/model-providers/`; user plugins of the same name override.
Full docs: https://hermes-agent.nousresearch.com/docs/integrations/providers

### Providers

| Provider | Auth | Key env var(s) |
|----------|------|----------------|
| openrouter | API key | `OPENROUTER_API_KEY` |
| anthropic | API key | `ANTHROPIC_API_KEY` (also `CLAUDE_CODE_OAUTH_TOKEN`) |
| nous | OAuth device code | `hermes auth add nous` (or `NOUS_API_KEY`) |
| openai-codex | OAuth | `hermes auth add openai-codex` |
| qwen-oauth | OAuth | `hermes auth add qwen-oauth` |
| minimax-oauth | OAuth | `hermes auth add minimax-oauth` |
| gemini | API key | `GOOGLE_API_KEY` or `GEMINI_API_KEY` |
| xai | API key | `XAI_API_KEY` (SuperGrok OAuth also supported) |
| deepseek | API key | `DEEPSEEK_API_KEY` |
| zai (GLM) | API key | `GLM_API_KEY` / `ZAI_API_KEY` |
| minimax / minimax-cn | API key | `MINIMAX_API_KEY` / `MINIMAX_CN_API_KEY` |
| kimi-coding / -cn | API key | `KIMI_API_KEY` / `KIMI_CN_API_KEY` |
| alibaba (+coding-plan) | API key | `DASHSCOPE_API_KEY` / `ALIBABA_CODING_PLAN_API_KEY` |
| xiaomi | API key | `XIAOMI_API_KEY` |
| huggingface | Token | `HF_TOKEN` |
| fireworks / novita / nvidia / deepinfra / gmi / arcee / stepfun / upstage / kilocode / ai-gateway / opencode-zen / opencode-go / ollama-cloud | API key | `<NAME>_API_KEY` |
| bedrock / vertex / azure-foundry | Cloud SDK / key | AWS SDK creds / Vertex ADC / `AZURE_FOUNDRY_API_KEY` |
| custom | Config | `model.base_url` + `model.api_key` in config.yaml |

GitHub Copilot (`copilot`, `copilot-acp`) is a labs plugin, not core: `hermes plugins install github-copilot`, then `hermes auth add copilot` (https://github.com/NousResearch/hermes-labs-plugins/tree/main/github-copilot).

Multiple credentials per provider pool and rotate automatically (`hermes auth`).
Fallback chain when the primary fails: `hermes fallback add|remove|list`.

### Provider session limits and safe rollover

When a provider is suspected of limiting a conversation, first establish what it counts from current provider documentation and a structured error observed on the exact route. Community reports are leads, not proof that a cap or session identifier applies to this account, model, or transport.

1. **Separate the possible counters.** Track physical inference requests (including transport retries), provider conversation/history turns, and model replies/agent rounds separately. Hermes counters scoped to one agent turn are not automatically session-wide quota counters; a tool execution is not itself an inference request, while a tool-heavy turn may contain several model requests.
2. **Find the actual upstream scope.** Inspect the active profile, provider adapter and outgoing session/conversation identifiers. Determine whether main, delegated, and auxiliary calls share that provider scope before aggregating them. Do not assume a new Hermes child or a resumed session maps to a fresh upstream quota scope.
3. **Trace the failure boundary.** Follow structured HTTP errors and failures embedded in streamed/terminal response payloads through parsing, normalization, retry and fallback. A response can report failure without raising the transport exception that the normal fallback classifier expects; repeated outer-loop retries are not successful recovery.
4. **Instrument where requests are sent.** Persist a counter/ledger keyed by provider, credential/account identity (without storing secrets), and verified upstream session scope. Count each actual attempt at the network boundary; record uncertain delivery conservatively and include retry attempts. Preserve separate turn/history/model-round metrics so one counter cannot masquerade as another.
5. **Match recovery to the limit.** For a confirmed request-per-session cap, checkpoint at a safe boundary and use a provider-supported fresh session/continuation before the cap. For a history-turn cap, compact or hand off a shorter history; counting network calls will not predict it. For a model-round cap, count assistant rounds, including tool loops. For account, token, concurrency, or transient rate limits, use bounded backoff or a verified fallback; starting a new conversation does not replenish those quotas.
6. **Use conservative thresholds only after verification.** Make soft/hard thresholds configurable from the confirmed provider limit and a margin for concurrent or uncertain sends. At the hard boundary, stop admitting more calls on that upstream scope. Handle a recognized limit once with bounded recovery, checkpoint pending work, and never replay completed external/tool side effects merely to resume.
7. **Test safely.** Exercise error classification, fallback dispatch, counters, restart persistence, and rollover with offline fixtures before live probing. Verify that a fresh continuation preserves the task without re-running completed effects. A static fallback check proves configuration/auth resolution only; test live inference only when authorized and appropriate, and report it separately.

Do not rotate credentials, fabricate client identity, or create sessions as a way to evade a provider's policy. Rollover is for a provider-supported session boundary and continuity, not bypassing account-wide limits.

### User-defined model aliases

Work with `/model <name>` in CLI and every gateway platform. Resolved by
`hermes_cli/model_switch.py::resolve_alias()`; user aliases are checked BEFORE
the built-in table, so a user `sonnet`/`grok` shadows the built-in.

```yaml
# Full form
model_aliases:
  fav:
    model: claude-sonnet-4.6
    provider: anthropic
  local-qwen:
    model: qwen3.5:397b
    provider: custom
    base_url: "https://ollama.com/v1"
  theta:
    model: theta-1
    provider: custom
    base_url: "https://theta.example.com/v1"
    key_env: THETA_API_KEY        # or: api_key: "${THETA_API_KEY}"

# Short form ("provider/model"), also via CLI:
#   hermes config set model.aliases.fav openrouter/anthropic/claude-sonnet-4.6
model:
  aliases:
    fav: openrouter/anthropic/claude-sonnet-4.6
```

`/model fav` — session-scoped; add `--global` to persist as default.

An alias with its own `base_url` authenticates with its own credential
(`api_key`, which also accepts a `"${VAR}"` reference, or `key_env`). With
neither set the key is resolved from the alias HOST, never carried over from
the provider that was active before the switch.

Built-in aliases (catalog-resolved against the active provider): `sonnet`,
`opus`, `haiku`, `claude`, `gpt5`, `gpt`, `codex`, `o3`, `o4`, `gemini`,
`deepseek`, `grok`, `llama`, `qwen`, `minimax`, `nemotron`, `kimi`, `glm`,
`step`, `mimo`, `trinity`.
