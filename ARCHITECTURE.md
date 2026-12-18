# Architecture — Opportunity Intelligence Agent

## Workflow (one repeatable run)

```
URL / pasted text / file
        │
        ▼
OpenMinion Agent (instructions, session_id, output_type=OpportunityAnalysis)
        │  forced_tools=["research_opportunity"]
        ▼
research_opportunity  @tool(min_scope="READ_ONLY", idempotent=True)
        │  SSRF-guarded fetch → HTML→text → deterministic extraction
        │  (deadline, rewards, eligibility, requirements, scam patterns,
        │   credibility checks, verified vs unverified separation)
        ▼
Local model via OpenMinion provider (Ollama qwen2.5:1.5b opp-qwen variant by default;
any documented provider works: openrouter/gemini/groq/openai/portal…)
        │  typed Pydantic output validated by the SDK
        ▼
save_report  @tool (write) ── approval_callback ──► human yes/no
        │
        ▼
report.json + telegram_draft.txt   (draft is NEVER auto-posted)
```

## Why this shape

- **OpenMinion is the runtime, not a wrapper.** Agent execution, tool
  dispatch, forced tool use, permission scopes, approval gating, session
  handling, typed-output validation and provider routing are all the SDK's.
  Our code contributes two tools, instructions, an output schema and a
  deterministic evidence extractor.
- **Evidence before opinion.** The read-only tool returns extracted evidence
  with provenance. The model must reason over that evidence and separate
  `verified_facts`, `unverified_claims`, `risk_flags`,
  `missing_information` and its own `assessment`. A professional-looking
  site is never treated as proof of legitimacy.
- **Deterministic core, model judgement.** Regex/keyword extraction is
  boring, testable offline, and reproducible; the model adds synthesis,
  prioritisation and the Telegram draft. `--offline` runs the deterministic
  scan only and is explicitly labelled NOT model-backed.
- **Human approval for writes.** `save_report` is a non-idempotent write
  tool; OpenMinion's `approval_callback` asks the human before it runs.
  Publishing (Telegram) is not implemented at all — only a draft is produced.

## Modules

| File | Role |
|---|---|
| `src/opp_intel/core.py` | Fetch (SSRF guard, size cap), HTML text extraction, opportunity extraction, scam-pattern + credibility checks, Markdown report + Telegram draft rendering. No model calls. |
| `src/opp_intel/agent.py` | OpenMinion integration: `Agent`, `@tool` definitions, forced tool, approval callback wiring, typed output, provider/timeout/validation error mapping. |
| `src/opp_intel/cli.py` | CLI: `--url/--text/--file`, `--offline`, `--approve ask/yes/no`, `--session-id`, `--model`, `--config`, `--diagnostics`. |
| `tests/test_core.py` | Offline unit tests + SDK import test + opt-in live-model test (`OPP_INTEL_LIVE_MODEL=1`). |
| `examples/` | Sample legitimate opportunity + scam-pattern example. |

## Security boundaries

- Fetch refuses private/loopback/link-local/reserved IPs (SSRF guard),
  http/https only, 2 MB cap, 20 s timeout. Redirect targets are fetched by
  urllib; the initial host is checked (see SECURITY.md for the residual
  redirect caveat).
- No API keys in code or repo; providers read keys from the environment.
  Default route (Ollama) needs no key at all.
- The only write action is saving a local report, gated by human approval.
