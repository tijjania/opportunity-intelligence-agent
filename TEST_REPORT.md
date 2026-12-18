# Test Report — actually executed 2026-12-17/18

Environment: Python 3.12.3, openminion 0.1.27, Ollama 0.40.23,
qwen2.5:1.5b (`opp-qwen` variant), 4 CPU / 8 GB. Raw evidence in
`demo/evidence/` (`tests.txt`, `live_test.txt`, `run_*.txt`,
`diagnostics.txt`, `approval.txt`).

## Results

| Test | Result |
|---|---|
| Dependency install (`pip install -r requirements.txt -e .`) | OK, openminion 0.1.27 |
| Syntax (`compileall src tests demo/build_demo.py`) | OK |
| Unit + SDK import (`unittest discover`) | **11 run, 10 passed, 1 skipped** (live test opt-in) in 7.9s |
| Live model test (`OPP_INTEL_LIVE_MODEL=1 …test_real_model_run`) | **1 passed** in 186.5s, real Ollama model, approval denied in test |
| Doctor smoke turn (`openminion doctor --check-turn`) | OK in 2m58s (llama3.2:3b) |
| Sample opportunity run (approve yes) | exit 0, 10m52s, report.json + telegram_draft.txt saved via approval |
| Scam example run (approve no) | exit 0, 3m48s, 6 risk flags, save denied → no report.json |
| Live URL run (hackathon page, approve yes) | exit 0, 14m12s, HTTP 200 evidence, $1,150 pool extracted |
| Invalid URL | exit 2 with clear error |
| SSRF loopback URL | exit 2, refused non-public address |
| Offline mode labelling | explicitly "NOT model-backed" |
| Secret scan (keys/tokens/private keys) | clean |

## Failures found and fixed during testing
- NO_PROXY bare-IPv6 → SDK `InvalidURL` provider error → sanitize in code.
- Provider/brain/chat default timeouts too low for CPU model → config tuning
  in `scripts/setup_local.sh`.
- Uncapped generation rambled >2,190 tokens → `num_predict=800` variant.
- Typed `output_type` finalization failed on 1.5B model → JSON-parse
  default, `--typed` kept for larger models.
- `forced_tools` occasionally ignored → one-retry guard + evidence merge.
- `save_report` called twice → idempotence guard.
- Money regex captured trailing comma (`$500,`) → fixed.
- SSRF guard refused proxy-synthesized 198.18.0.0/15 DNS → explicit allow.
- llama3.2:3b full turn timed out at 900s → documented; qwen2.5:1.5b used.

## Not tested
- Portal / Gemma4 (no access, optional).
- Hosted providers (no API keys provided, by design).
- Memory/skills/tasks/delegation (not used in this workflow).
