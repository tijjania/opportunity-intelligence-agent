# What We Learned — actionable feedback for OpenMinion / Cortensor

Built on `openminion==0.1.27`, Ollama local models, 4 CPU / 8 GB, no keys.

## What worked well
- Documented programmatic API (`Agent`, `@tool`, `forced_tools`,
  `session_id`, `approval_callback`, typed output, error types) was enough
  to build a real agent without reading SDK internals.
- `openminion setup --list-providers` + `doctor --check-turn` gave a clear
  provider picture and a real-turn smoke test with remediation hints.
- Permission scopes + approval callback are the right shape for
  human-gated writes; approve/deny both behaved correctly.
- Sessions + `sessions timeline` made failed runs inspectable.

## Rough edges, in priority order
1. **Document `approval_callback`.** Its `(tool_name, args, approval_id)`
   signature is only discoverable via issue #852 / peer code. One docs
   paragraph + example would unblock every human-approval workflow.
2. **Local-model defaults time out.** Provider 60s / brain 300s / chat 90s
   and 100 loop steps assume a fast hosted model. A documented
   "small local model" config profile (or `setup --provider ollama`
   applying sane local timeouts) would save every CPU-only builder hours.
3. **Typed-output finalization is brittle on small models** and its failure
   mode is confusing: tools already ran and saved, then the turn fails with
   "finalization_status contract" / "internal decision error" wrapped as
   schema validation. A fallback that returns the model's text + tool
   results with a warning would be far more usable.
4. **Timeouts disguised as validation errors.** The 300s brain limit
   surfaced as `AgentOutputValidationError`. Please surface a timeout type.
5. **`forced_tools` not always honoured** (small model answered directly,
   no tool call, no warning). Either enforce, retry internally, or report
   `forced_tool_not_called` in the result so apps can react.
6. **Proxy env parsing:** bare IPv6 in `NO_PROXY` (`::1`) produced
   `ProviderError: InvalidURL: Invalid port: ':1]'` with advice to "retry
   or switch models". Validate/sanitize proxy env and name the real cause.
7. **Turn latency opacity:** a turn makes many internal model calls; on CPU
   that's minutes with no progress signal in the programmatic API. A
   step/progress callback (or `run_stream` events for internal phases)
   would help builders set expectations and timeouts.
8. **Docs/repo discoverability:** hackathon materials pointed at
   `cortensor/openminion` and a GitBook URL that 404; the real repo is
   `openminion/openminion` and docs are at openminion.com/docs. The
   dedicated submission repo URL was still TBD on the official page days
   before deadline; entries landed in `cortensor/community-projects`.

## Bug-report status
- #852 (approval_callback undocumented / TypeError swallowed) and #774
  (Handoff cannot bound/approve delegated runs) are pre-existing; we did
  not claim them.
- Items 4–6 above were reproduced locally on 0.1.27 with logs in
  `demo/evidence/`. Per hackathon rules we will file/confirm with the team
  before any fix PR; no upstream PR was submitted unilaterally.

## What we'd build next
Hosted-model comparison (Portal `oss-20b` when access allows), memory for
repeat-opportunity tracking, and a scheduled watchlist task — in that order,
only if each genuinely improves the workflow.
