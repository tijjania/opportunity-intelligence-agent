# Progress log
## 2026-12-17
- [x] Verified official URLs: cortensor/openminion 404 -> openminion/openminion; gitbook 404 -> openminion.com/docs; cortensor.com 200; hackathon page docs-v2.cortensor.network/ecosystem/hackathon-5; DoraHacks 2418; submission PRs to cortensor/community-projects apps/ (PR #181 evidence). See ../research/RESEARCH_LOG.md
- [x] Documented OpenMinion 0.1 API mapped (Agent/tool/forced_tools/output_type/session/approval_callback/ProviderError). approval_callback signature from issue #852 (undocumented).
- [x] Deterministic core built: SSRF-guarded fetch, HTML text extraction, deadline/reward/eligibility/requirements extraction, scam-pattern + credibility checks, verified-vs-unverified report (JSON+MD), Telegram draft, human-approval gate design.
- [x] OpenMinion runtime layer written (src/opp_intel/agent.py): forced read-only research tool, approval-gated save_report write tool, typed Pydantic output, session, timeout, provider/timeout/validation error handling.
- [x] Tests: 11 run, 9 passed, 2 skipped (SDK import + real model — SDK not installed). Offline e2e on sample + scam examples verified; invalid URL exit 2; diagnostics verified.
- [ ] BLOCKED: SDK wheel flagged by execution-risk check — install/run pending explicit user approval.
- [ ] BLOCKED: no provider API key in VM, no Ollama. Real model route needs approval to install Ollama+small local model OR a free-tier key (OpenRouter/Gemini/Groq) supplied securely (not in chat).
- [ ] GitHub public repo, demo video, submission PR — after real model run.
- [x] User approved SDK install + Ollama local model (2026-12-17 13:44 PST).
- [x] Installed openminion==0.1.27 in venv; SDK import test passes.
- [x] Installed Ollama 0.40.23; pulled llama3.2:3b and qwen2.5:1.5b.
      llama full turn timed out 900s; qwen opp-qwen variant is default.
- [x] doctor --check-turn OK (2m58s). Fixed NO_PROXY IPv6 InvalidURL,
      config timeouts, num_predict cap, typed-output fallback, forced-tool
      retry, save idempotence, money regex, SSRF 198.18/15 proxy DNS.
- [x] Real runs exit 0: sample approve-yes 10m52s, scam approve-no 3m48s
      (6 risk flags, no save), live hackathon URL 14m12s ($1,150 extracted).
- [x] Tests: 11 run / 10 passed / 1 skipped offline; live model test
      1 passed in 186.5s. Secret scan clean.
- [ ] Demo video, GitHub public repo, submission PR/DoraHacks (user go-ahead).
