# Building Blocks Tested — OpenMinion 0.1.27

Environment: Python 3.12.3, `openminion==0.1.27` (PyPI), Ollama 0.40.23,
model `qwen2.5:1.5b` as local variant `opp-qwen` (num_ctx 8192,
num_predict 800, temperature 0.2), 4 CPU / 8 GB VM, no API keys.
Also tried `llama3.2:3b` (see Models). Evidence: `demo/evidence/`,
`output/*/run_result.json`, demo video.

| Block | Used? | Worked? | Evidence |
|---|---|---|---|
| Agent execution | Yes | Yes, slow locally | Real runs exit 0; sample run 10m52s |
| Models (Ollama provider) | Yes | Yes with tuning | doctor --check-turn OK; qwen2.5:1.5b + llama3.2:3b |
| Tools | Yes | Mostly | forced READ_ONLY research tool + save_report write tool |
| Permissions / approval | Yes | Yes | approval_callback approve + deny paths |
| Sessions | Yes | Yes | session_id per run; `openminion sessions timeline` |
| Typed output (`output_type`) | Yes | Failed on 1.5B | finalization_status contract errors; `--typed` flag kept |
| Timeouts / errors | Yes | Yes | TurnTimeoutError, ProviderError, validation error observed |
| Diagnostics | Yes | Yes | `doctor --check-turn`, `setup --list-providers`, `--diagnostics` |
| Memory | No | — | disabled for small-model latency; workflow doesn't need it |
| Skills | No | — | not needed |
| Tasks | No | — | not needed |
| Delegation / Handoff | No | — | single-agent workflow; issue #774 noted |
| Portal / Gemma4 | No | — | no access; optional per brief |

## Agent execution
`Agent(instructions, tools, forced_tools, session_id)` + `agent.run(prompt,
timeout_seconds, approval_callback)`. Works end-to-end. Rough edge: one turn
makes many internal model calls (classify/plan/tool-select/reflect…), so on
CPU each call is 15s–3m20s and a turn takes minutes. Hosted models would
hide this; local builders feel it.

## Models
- `llama3.2:3b`: doctor turn succeeded (2m58s after proxy fix) but a full
  agent turn timed out at 900s (15m07s, TurnTimeoutError).
- `qwen2.5:1.5b`: faster; uncapped generation rambled past 2,190 tokens.
  Capping `num_predict=800` + `num_ctx=8192` via a Modelfile variant fixed it.
- Defaults that hurt locally: provider `timeout_seconds=60`,
  `brain_turn_timeout_seconds=300`, `chat_turn_timeout_seconds=90`,
  `agent_loop_max_steps=100`. We tuned the generated config
  (`scripts/setup_local.sh`): provider 900s, brain/chat 1200s, steps 8,
  native tool strategy, memory/plugins off.

## Tools
`@tool(min_scope="READ_ONLY", idempotent=True)` research tool and a write
`save_report` tool. Forced tool usually ran, but in one run the model
answered directly with no tool call despite `forced_tools` — we added a
one-retry guard and evidence merging. `save_report` was sometimes called
twice; we added an idempotence guard in our tool.

## Permissions / approval
`approval_callback(tool_name, args, approval_id) -> bool` gated the write
tool in both approve and deny runs. This signature is **not documented**
(known issue #852, not ours); we confirmed it from that issue + peer entries.

## Sessions
Distinct `session_id` per run; `openminion sessions timeline <id>` showed
events including failed runs. Useful diagnostics.

## Typed output
`output_type=<Pydantic model>` repeatedly failed with the 1.5B model:
"General act work ended without the required typed finalization_status
contract" and "I hit an internal decision error…", surfaced as
`AgentOutputValidationError` even though tools had already run and saved.
Default route now parses the model's JSON reply and merges deterministic
evidence; `--typed` keeps the SDK path for larger/hosted models.

## Errors observed (real, reproduced)
1. `ProviderError: InvalidURL: Invalid port: ':1]'` when `NO_PROXY`
   contained bare IPv6 entries (`::1`). Misleading message ("retry or
   switch models") for a proxy-parsing problem. Workaround in code:
   sanitize NO_PROXY to loopback. Check existing issues before claiming
   originality — see WHAT_WE_LEARNED.
2. Brain-turn 300s limit surfaced as schema-validation error with raw text
   "turn time limit reached (300s/300s)" — timeout disguised as validation.
3. Doctor smoke turn initially got provider 500s at the 60s timeout and
   retried before succeeding.

## Diagnostics
`setup --list-providers` (ollama: no credential, llama3.1 recommended),
`doctor --check-turn` (config/storage/provider/security checks + real turn),
`sessions timeline`. Doctor's remediation hints were genuinely useful.
