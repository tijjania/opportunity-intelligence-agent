#!/usr/bin/env bash
# Reproducible local setup: Ollama small model + OpenMinion config tuning.
# Why tuning: on a 4 CPU / 8 GB VM the SDK defaults (60s provider timeout,
# 300s brain-turn limit, 4096 ctx, uncapped generation) make a small local
# model time out or ramble. These are config values in the generated
# .openminion/agents.json, not SDK code changes.
set -euo pipefail
cd "$(dirname "$0")/.."
ollama pull qwen2.5:1.5b
printf 'FROM qwen2.5:1.5b\nPARAMETER num_ctx 8192\nPARAMETER num_predict 800\nPARAMETER temperature 0.2\nPARAMETER repeat_penalty 1.1\n' > /tmp/Modelfile.opp-qwen
ollama create opp-qwen -f /tmp/Modelfile.opp-qwen
.venv/bin/openminion setup --provider ollama --model opp-qwen --no-chat
.venv/bin/python - <<'PY'
import json, pathlib
p = pathlib.Path(".openminion/agents.json")
d = json.loads(p.read_text())
d["providers"]["ollama"]["timeout_seconds"] = 900
d["providers"]["ollama"]["tool_call_strategy"] = "native"
r = d["runtime"]
r["brain_turn_timeout_seconds"] = 1200
r["chat_turn_timeout_seconds"] = 1200
r["agent_loop_max_steps"] = 8
r["agent_loop_tool_result_max_chars"] = 6000
r["memory_enabled"] = False
r["tool_selection"]["validation_retry_max"] = 2
d["enabled_plugins"] = []
d["gateway"]["api_turn_timeout_seconds"] = 1200
p.write_text(json.dumps(d, indent=2))
print("OpenMinion config tuned for small local model")
PY
echo "Verify: .venv/bin/openminion doctor --check-turn"
echo "Run:    .venv/bin/opp-intel --file examples/sample_opportunity.txt --approve ask --timeout 1200"
