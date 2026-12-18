# Security

## Secrets
- No API keys, tokens or credentials are stored in this repository.
  `.env` is git-ignored; `.env.example` contains names only, no values.
- The default model route is local Ollama — no key required, no data
  leaves the machine. Hosted providers (OpenRouter/Gemini/Groq/OpenAI/
  Cortensor Portal) read keys from environment variables only.

## SSRF / fetching untrusted URLs
The agent fetches user-supplied opportunity URLs, so `fetch_url`:
- allows only `http`/`https` with a hostname;
- resolves the host and refuses private, loopback, link-local and
  reserved addresses before connecting;
- caps response size at 2 MB and time at 20 s;
- parses HTML as text only (scripts/styles stripped, nothing executed).

Residual caveat: urllib follows redirects automatically; the redirect
target host is not re-checked against the SSRF guard. Treat the agent as
a research tool for semi-trusted URLs, not a hardened public fetcher.
DNS-rebinding (TOCTOU between resolution check and connect) is likewise
out of scope for this hackathon build and noted here honestly.

## Human approval
- The only write tool (`save_report`, local disk) is gated by OpenMinion's
  `approval_callback`; the human sees the tool name, approval id and an
  argument preview and must explicitly approve.
- The Telegram announcement is generated as a **draft file only**. There
  is no posting code, no bot token handling, and no external action path.

## Output safety
Reports distinguish verified facts from unverified claims, flag
scam patterns (guaranteed returns, send-crypto-get-more, seed-phrase
requests, pay-to-claim fees, urgency pressure, implausible APY), and
state that they are not financial advice and do not certify legitimacy.

## Reporting
Security-sensitive findings about OpenMinion/Cortensor should go through
the OpenMinion security policy / hackathon team privately, per the
Hackathon #5 brief — not in public issues.
