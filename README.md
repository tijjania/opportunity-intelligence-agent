# Opportunity Intelligence Agent — Powered by OpenMinion

A small, working AI agent built with the **OpenMinion 0.1 Python SDK**
(`openminion==0.1.27`) for **Cortensor Hackathon #5**. It researches a Web3
opportunity (hackathon, grant, airdrop, bounty…) from a URL or pasted
description and produces a structured intelligence report that separates
**verified facts**, **unverified claims**, **risk flags** and the agent's
own **assessment** — plus a Telegram announcement *draft* that is never
posted without human approval.

## OpenMinion SDK workflow

OpenMinion is the runtime, not a wrapper:

1. `Agent(instructions=…, tools=[…], forced_tools=["research_opportunity"],
   output_type=OpportunityAnalysis, session_id=…)` — agent execution,
   session handling and typed-output validation are the SDK's.
2. `research_opportunity` is a `@tool(min_scope="READ_ONLY", idempotent=True)`
   tool the model is **forced** to call first. It fetches the source
   (SSRF-guarded), extracts evidence deterministically (deadline, rewards,
   eligibility, requirements, scam patterns, credibility checks) and returns
   it as JSON.
3. The model reasons over that evidence and must return the typed
   `OpportunityAnalysis` schema (Pydantic), validated by the SDK.
4. Typed output (`output_type`) is supported via `--typed`; on the 1.5B
   local model its finalization contract repeatedly failed, so the default
   local route parses the model's JSON reply and merges tool evidence
   (see BUILDING_BLOCKS_TESTED.md).
5. `save_report` is a write tool gated by OpenMinion's
   `approval_callback` — the human sees the tool, approval id and argument
   preview and decides. Deny it and nothing is written.
6. `ProviderError` / `TurnTimeoutError` / `AgentOutputValidationError` are
   caught and reported with their documented fields.

See [BUILDING_BLOCKS_TESTED.md](BUILDING_BLOCKS_TESTED.md) for what was
exercised, what worked and what broke, and
[WHAT_WE_LEARNED.md](WHAT_WE_LEARNED.md) for product feedback.

## Setup (reproducible, no API key needed)

Requirements: Python ≥ 3.11, [Ollama](https://ollama.com) for the default
local model route.

```bash
git clone <this-repo> && cd opportunity-intelligence-agent
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt -e .

# local model (free, no key) — small model that runs on 4 CPU / 8 GB.
# This also creates an 8192-ctx / capped-generation variant and tunes the
# generated OpenMinion config timeouts (see script header for why).
./scripts/setup_local.sh
.venv/bin/openminion doctor --check-turn   # real model turn smoke check
.venv/bin/opp-intel --diagnostics
```

Hosted alternative: export one provider key (e.g. `OPENROUTER_API_KEY`,
`GEMINI_API_KEY`, `GROQ_API_KEY`, `CORTENSOR_API_KEY` for Portal) and run
`openminion setup --provider <id> --model <model> --no-chat`. See
`.env.example` (names only — never commit real keys).

## Run

```bash
# Real model-backed run on the bundled example (asks before saving)
.venv/bin/opp-intel --file examples/sample_opportunity.txt --approve ask --timeout 1200

# Research a live URL (e.g. the hackathon page itself)
.venv/bin/opp-intel --url https://docs-v2.cortensor.network/ecosystem/hackathon-5/ --approve ask --timeout 1200

# Scam-pattern example — watch the risk flags
.venv/bin/opp-intel --file examples/scam_opportunity.txt --approve no

# Deterministic evidence scan only (explicitly NOT model-backed)
.venv/bin/opp-intel --file examples/sample_opportunity.txt --offline
```

Outputs land in `output/`: `run_result.json` (full run incl. evidence),
`report.json` + `telegram_draft.txt` (only if you approve the save).
The Telegram text is a draft — this project contains no posting code.

One-command example: `./run.sh`

## Tests

```bash
.venv/bin/python -m unittest discover -s tests -v
OPP_INTEL_LIVE_MODEL=1 .venv/bin/python -m unittest discover -s tests -v  # + real model test
```

Exact results from our run: [TEST_REPORT.md](TEST_REPORT.md).

## Docs

- [ARCHITECTURE.md](ARCHITECTURE.md) — design and module map
- [BUILDING_BLOCKS_TESTED.md](BUILDING_BLOCKS_TESTED.md) — SDK blocks, evidence, rough edges
- [WHAT_WE_LEARNED.md](WHAT_WE_LEARNED.md) — actionable product feedback
- [TEST_REPORT.md](TEST_REPORT.md) — tests actually executed
- [SECURITY.md](SECURITY.md) — SSRF guard, secrets, approval boundary
- [PROGRESS_LOG.md](PROGRESS_LOG.md) — build log

## License

MIT. External dependencies: `openminion==0.1.27`, `pydantic>=2`
(and Ollama + `qwen2.5:1.5b (as local `opp-qwen` variant)` for the default local model route).
