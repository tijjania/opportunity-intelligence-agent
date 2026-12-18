"""OpenMinion runtime integration — the agent's actual execution path.

Uses only the documented OpenMinion 0.1 Python API
(https://www.openminion.com/docs/getting-started/quickstart-programmatic/):
Agent, tool, ProviderError, TurnTimeoutError, AgentOutputValidationError,
output_type (Pydantic), forced_tools, session_id, approval_callback,
timeout_seconds, config_path.

Workflow: the model MUST call the read-only `research_opportunity` tool
(forced), which fetches/extracts evidence deterministically; the model then
returns a typed OpportunityAnalysis separating verified facts, unverified
claims and its own assessment. Saving/publishing is a separate write tool
gated by OpenMinion's approval_callback — the human decides.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Callable

from .core import FetchError, doc_from_text, extract, fetch_url, report_markdown, telegram_draft, to_dict

log = logging.getLogger("opp_intel.agent")

INSTRUCTIONS = """You are the Opportunity Intelligence Agent. Research one Web3
opportunity and produce a structured intelligence report.
Rules:
1. Call research_opportunity first and base every fact on its evidence.
2. Never claim an opportunity is legitimate because a site looks professional.
3. Separate verified_facts (observed in fetched source), unverified_claims
   (asserted by the source, not corroborated) and your own assessment.
4. Flag suspicious claims, missing deadlines/eligibility, and risks.
5. Write a short Telegram announcement draft; it is a DRAFT for human approval.
6. Keep every list to at most 3 short items. Be concise.
7. After analysis, call save_report once with a one-paragraph summary and
   the Telegram draft. Saving requires human approval.
Final reply: one JSON object only, keys: title, organization, deadline,
rewards, eligibility, requirements, verified_facts, unverified_claims,
risk_flags, missing_information, assessment, confidence, telegram_draft."""


def _pydantic_model():
    from pydantic import BaseModel, Field

    class OpportunityAnalysis(BaseModel):
        title: str = "Opportunity"
        organization: str = "Unknown"
        deadline: str | None = None
        rewards: list[str] = Field(default_factory=list)
        eligibility: list[str] = Field(default_factory=list)
        requirements: list[str] = Field(default_factory=list)
        verified_facts: list[str] = Field(default_factory=list)
        unverified_claims: list[str] = Field(default_factory=list)
        risk_flags: list[str] = Field(default_factory=list)
        missing_information: list[str] = Field(default_factory=list)
        assessment: str = ""
        confidence: str = "low"
        telegram_draft: str = ""

    return OpportunityAnalysis


class AgentUnavailable(RuntimeError):
    pass


def sdk_version() -> str:
    try:
        import openminion
    except ImportError as exc:
        raise AgentUnavailable(
            "openminion is not installed. Run: pip install -r requirements.txt") from exc
    return getattr(openminion, "__version__", "unknown")


def _parse_analysis(text: str, ev: dict[str, Any]) -> dict[str, Any]:
    """Parse model JSON reply; fall back to evidence fields + raw summary."""
    parsed: dict[str, Any] = {}
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        try:
            candidate = json.loads(text[start:end + 1])
            if isinstance(candidate, dict):
                parsed = candidate
        except json.JSONDecodeError:
            parsed = {}
    base = {
        "title": ev.get("title", "Opportunity"),
        "organization": ev.get("organization", "Unknown"),
        "deadline": ev.get("deadline"),
        "rewards": ev.get("rewards", []),
        "eligibility": ev.get("eligibility", []),
        "requirements": ev.get("requirements", []),
        "verified_facts": ev.get("verified_facts", []),
        "unverified_claims": ev.get("unverified_claims", []),
        "risk_flags": ev.get("risk_flags", []),
        "missing_information": ev.get("missing_information", []),
        "assessment": text.strip()[:2000],
        "confidence": ev.get("confidence", "low"),
        "telegram_draft": "",
    }
    for key, value in parsed.items():
        if value not in (None, "", []):
            base[key] = value
    return base


def run_agent(source: str, *, is_url: bool, session_id: str,
              approval: Callable[[str, dict, str], bool],
              config_path: str | None = None, model: str | None = None,
              timeout_seconds: float = 300.0, out_dir: Path | None = None,
              typed: bool = False) -> dict[str, Any]:
    """Real model-backed run through OpenMinion. Raises on provider failure."""
    # Local providers (Ollama on 127.0.0.1) must bypass any HTTP proxy.
    # Observed: a NO_PROXY containing bare IPv6 entries (e.g. "::1") makes
    # the SDK's HTTP client raise InvalidURL "Invalid port: ':1]'", surfaced
    # as a generic provider error. Sanitize to loopback names for this run.
    for var in ("NO_PROXY", "no_proxy"):
        cur = os.environ.get(var, "")
        if "::" in cur or "127.0.0.1" not in cur:
            keep = [e for e in cur.split(",") if e and "::" not in e]
            os.environ[var] = ",".join(dict.fromkeys(keep + ["127.0.0.1", "localhost"]))
    try:
        from openminion import (Agent, AgentOutputValidationError, ProviderError,
                                TurnTimeoutError, tool)
    except ImportError as exc:
        raise AgentUnavailable(
            "openminion is not installed. Run: pip install -r requirements.txt") from exc

    evidence: dict[str, Any] = {}
    saved = {"done": False}

    @tool(min_scope="READ_ONLY", idempotent=True)
    def research_opportunity(target: str) -> str:
        """Fetch an opportunity URL (or use pasted text) and return extracted evidence as JSON."""
        doc = fetch_url(target) if target.startswith(("http://", "https://")) else doc_from_text(target)
        opp = extract(doc)
        evidence["opportunity"] = to_dict(opp)
        evidence["source_title"] = doc.title
        return json.dumps({"title": doc.title, "url": doc.url,
                           "evidence": to_dict(opp),
                           "source_excerpt": doc.text[:1500]})

    @tool(idempotent=False)
    def save_report(summary: str, telegram_draft: str) -> str:
        """Save the approved report (evidence + model summary) and Telegram draft. Write action."""
        if saved["done"]:
            return "Report already saved; not saving twice."
        if out_dir is None:
            return "No output directory configured; nothing saved."
        out_dir.mkdir(parents=True, exist_ok=True)
        data = {"summary": summary, "evidence": evidence.get("opportunity"),
                "telegram_draft": telegram_draft}
        (out_dir / "report.json").write_text(json.dumps(data, indent=2))
        (out_dir / "telegram_draft.txt").write_text(telegram_draft)
        saved["done"] = True
        evidence["summary"] = summary
        evidence["telegram_draft"] = telegram_draft
        return f"Saved report to {out_dir}/report.json"

    Analysis = _pydantic_model()
    kwargs: dict[str, Any] = dict(
        instructions=INSTRUCTIONS,
        tools=[research_opportunity, save_report],
        forced_tools=["research_opportunity"],
        session_id=session_id,
    )
    if typed:
        # Typed output is supported and was tested; with a 1.5B local model
        # the SDK's typed finalization contract repeatedly failed, so the
        # default local route parses the model's JSON reply instead.
        kwargs["output_type"] = Analysis
    if config_path:
        kwargs["config_path"] = config_path
    if model:
        kwargs["model"] = model
    prompt = (f"Research this opportunity URL: {source}" if is_url
              else f"Research this opportunity description:\n{source}")
    prompt += ("\nThen call save_report with a short summary and the Telegram draft.")
    result = None
    for attempt in range(2):
        # Observed: forced_tools is not always honoured by a small local
        # model (it answered directly, no tool call). Retry once, stronger.
        attempt_prompt = prompt if attempt == 0 else (
            "You MUST call the research_opportunity tool first, then "
            "save_report. Do not answer from the prompt alone.\n" + prompt)
        try:
            with Agent(**kwargs) as agent:
                result = agent.run(attempt_prompt, timeout_seconds=timeout_seconds,
                                   approval_callback=approval)
        except (ProviderError, TurnTimeoutError, AgentOutputValidationError):
            raise
        if evidence.get("opportunity"):
            break
        log.warning("research tool not called on attempt %d; retrying", attempt + 1)
    try:
        pass
    except ProviderError as exc:  # documented public exception
        raise AgentUnavailable(f"Provider failed [{exc.code}]: {exc.message}") from exc
    except TurnTimeoutError as exc:
        raise AgentUnavailable(f"Turn timed out after {timeout_seconds}s: {exc}") from exc
    except AgentOutputValidationError as exc:
        raise AgentUnavailable(
            f"Model output failed schema validation. Raw text preserved: {exc.raw_text[:500]}") from exc
    if typed:
        analysis = result.output
        analysis_dict = (analysis.model_dump() if hasattr(analysis, "model_dump")
                         else dict(analysis))
    else:
        analysis_dict = _parse_analysis(result.text, evidence.get("opportunity") or {})
        if evidence.get("telegram_draft") and not analysis_dict.get("telegram_draft"):
            analysis_dict["telegram_draft"] = evidence["telegram_draft"]
        if "finalization_status" in str(analysis_dict.get("assessment", "")):
            analysis_dict["assessment"] = evidence.get("summary") or analysis_dict["assessment"]
    return {
        "mode": "openminion-model-backed",
        "sdk_version": sdk_version(),
        "session_id": result.session_id,
        "run_id": getattr(result, "run_id", None),
        "typed_output": typed,
        "analysis": analysis_dict,
        "evidence": evidence.get("opportunity"),
        "raw_text": result.text,
    }


def run_deterministic(source: str, *, is_url: bool) -> dict[str, Any]:
    """Offline evidence scan. Explicitly NOT model-backed; for tests/fallback."""
    doc = fetch_url(source) if is_url else doc_from_text(source)
    opp = extract(doc)
    return {
        "mode": "deterministic-offline (NOT model-backed)",
        "analysis": {**to_dict(opp), "telegram_draft": telegram_draft(opp)},
        "report_markdown": report_markdown(opp, "deterministic offline scan (no model)"),
        "telegram_draft": telegram_draft(opp),
    }


def provider_env_present() -> dict[str, bool]:
    names = ["OPENAI_API_KEY", "ANTHROPIC_API_KEY", "OPENROUTER_API_KEY",
             "GEMINI_API_KEY", "GROQ_API_KEY", "CEREBRAS_API_KEY",
             "CORTENSOR_API_KEY", "DEEPSEEK_API_KEY", "ZAI_API_KEY"]
    return {n: bool(os.environ.get(n)) for n in names}
