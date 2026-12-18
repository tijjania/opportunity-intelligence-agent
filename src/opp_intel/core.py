"""Deterministic core: fetch, extract, credibility checks, report rendering.

No model calls here. Everything in this module is unit-testable offline and
produces *evidence* (quoted source lines) that the OpenMinion agent reasons
over. Facts extracted here are labelled by provenance; nothing here claims an
opportunity is legitimate.
"""
from __future__ import annotations

import html
import ipaddress
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser

MAX_BYTES = 2_000_000
USER_AGENT = "OpportunityIntelligenceAgent/0.1 (+hackathon research; contact: repo owner)"


class FetchError(RuntimeError):
    pass


@dataclass
class SourceDoc:
    url: str | None
    title: str
    text: str
    fetched_at: str
    http_status: int | None = None
    final_url: str | None = None


@dataclass
class Check:
    name: str
    status: str  # pass | warn | fail | unknown
    evidence: str


@dataclass
class Opportunity:
    title: str = "Unknown"
    organization: str = "Unknown"
    source_url: str | None = None
    deadline: str | None = None
    rewards: list[str] = field(default_factory=list)
    eligibility: list[str] = field(default_factory=list)
    requirements: list[str] = field(default_factory=list)
    conditions: list[str] = field(default_factory=list)
    verified_facts: list[str] = field(default_factory=list)
    unverified_claims: list[str] = field(default_factory=list)
    risk_flags: list[str] = field(default_factory=list)
    missing_information: list[str] = field(default_factory=list)
    checks: list[Check] = field(default_factory=list)
    assessment: str = ""
    confidence: str = "low"


# ---------------------------------------------------------------- fetch ----
class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "head"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title = ""
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        if tag == "title":
            self._in_title = True
        if tag in {"p", "br", "li", "h1", "h2", "h3", "tr"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self._skip and data.strip():
            self.parts.append(data.strip() + " ")


def _assert_public_host(host: str) -> None:
    """SSRF guard: refuse private/loopback/link-local targets."""
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise FetchError(f"DNS resolution failed for {host}: {exc}") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        # 198.18.0.0/15 is the benchmarking range; some corporate/VM proxies
        # synthesize DNS answers in it for public hosts. It is not a LAN
        # range, so allow it explicitly (observed in our VM).
        if ip in ipaddress.ip_network("198.18.0.0/15"):
            continue
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise FetchError(f"Refusing non-public address {ip} for host {host}")


def fetch_url(url: str, timeout: float = 20.0) -> SourceDoc:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise FetchError(f"Invalid URL (need http/https with host): {url!r}")
    _assert_public_host(parsed.hostname)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(MAX_BYTES + 1)[:MAX_BYTES]
            status, final = resp.status, resp.geturl()
            ctype = resp.headers.get_content_type()
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise FetchError(f"Fetch failed for {url}: {exc}") from exc
    text_raw = raw.decode("utf-8", errors="replace")
    if ctype == "text/html" or "<html" in text_raw[:500].lower():
        parser = _TextExtractor()
        parser.feed(text_raw)
        text = re.sub(r"[ \t]+", " ", "".join(parser.parts))
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        title = html.unescape(parser.title).strip() or parsed.hostname
    else:
        text, title = text_raw.strip(), parsed.hostname
    if not text:
        raise FetchError(f"No readable text extracted from {url}")
    return SourceDoc(url=url, title=title, text=text[:60_000],
                     fetched_at=datetime.now(timezone.utc).isoformat(),
                     http_status=status, final_url=final)


def doc_from_text(text: str, title: str = "Pasted opportunity description") -> SourceDoc:
    if not text or not text.strip():
        raise FetchError("Empty opportunity description")
    return SourceDoc(url=None, title=title, text=text.strip()[:60_000],
                     fetched_at=datetime.now(timezone.utc).isoformat())


# ------------------------------------------------------------- extraction ----
_DATE = re.compile(
    r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
    r"\s+\d{1,2}(?:st|nd|rd|th)?,?\s+20\d{2}\b"
    r"|\b20\d{2}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/20\d{2}\b", re.I)
_MONEY = re.compile(
    r"(?:\$|USD\s?|USDT\s?|USDC\s?)\d(?:[\d,]*\d)?(?:\.\d+)?[kKmM]?"
    r"|[\d,]+(?:\.\d+)?\s?(?:USDT|USDC|USD|ETH|BTC|SOL|COR)\b")
_DEADLINE_KW = ("deadline", "closes", "closing", "submit by", "submission",
                "entries close", "apply by", "ends on", "until")
_REWARD_KW = ("prize", "reward", "grant", "pool", "winner", "bounty", "award")
_ELIG_KW = ("eligible", "eligibility", "open to", "must be", "residents",
            "age", "kyc", "team of", "members")
_REQ_KW = ("submit", "required", "must include", "application", "register",
           "demo video", "repository", "readme")
_RISK_PATTERNS = [
    (r"guaranteed (?:returns?|profit|income)", "Guaranteed-return claim"),
    (r"send (?:\d|usdt|eth|btc|crypto).{0,40}(?:receive|double|back)", "Send-crypto-get-more pattern"),
    (r"seed phrase|private key|recovery phrase", "Asks for seed phrase / private key"),
    (r"pay (?:a )?(?:fee|deposit).{0,30}(?:claim|unlock|release)", "Pay-to-claim fee pattern"),
    (r"act now|limited slots|only \d+ spots left", "Urgency pressure language"),
    (r"\b\d{3,}%\s*(?:apy|returns?|profit)", "Implausibly high return claim"),
]


def _lines_with(text: str, keywords: tuple[str, ...], limit: int = 6) -> list[str]:
    out: list[str] = []
    for line in re.split(r"[\n.;]", text):
        s = " ".join(line.split())
        if 12 <= len(s) <= 300 and any(k in s.lower() for k in keywords):
            if s not in out:
                out.append(s)
        if len(out) >= limit:
            break
    return out


def extract(doc: SourceDoc) -> Opportunity:
    opp = Opportunity(title=doc.title, source_url=doc.final_url or doc.url)
    dates = _DATE.findall(doc.text)
    deadline_lines = [ln for ln in _lines_with(doc.text, _DEADLINE_KW, 10)
                      if _DATE.search(ln)]
    if deadline_lines:
        m = _DATE.search(deadline_lines[0])
        opp.deadline = m.group(0) if m else None
        opp.verified_facts.append(f"Deadline stated in source: {deadline_lines[0]}")
    elif dates:
        opp.missing_information.append(
            f"Dates appear ({', '.join(dates[:3])}) but none is clearly labelled a deadline.")
    else:
        opp.missing_information.append("No deadline date found in source text.")
    opp.rewards = sorted(set(_MONEY.findall(doc.text)))[:8]
    for ln in _lines_with(doc.text, _REWARD_KW, 4):
        opp.unverified_claims.append(f"Reward claim (source-stated, not independently verified): {ln}")
    if not opp.rewards:
        opp.missing_information.append("No concrete reward amount found.")
    opp.eligibility = _lines_with(doc.text, _ELIG_KW)
    if not opp.eligibility:
        opp.missing_information.append("Eligibility requirements not stated in source.")
    opp.requirements = _lines_with(doc.text, _REQ_KW)
    host = urllib.parse.urlparse(doc.url).hostname if doc.url else None
    if host:
        opp.organization = host
        opp.verified_facts.append(
            f"Source fetched live: HTTP {doc.http_status} from {doc.final_url or doc.url} at {doc.fetched_at}.")
    else:
        opp.unverified_claims.append("Input was pasted text; no source URL to verify against.")
    for pattern, label in _RISK_PATTERNS:
        m = re.search(pattern, doc.text, re.I)
        if m:
            opp.risk_flags.append(f"{label}: \"{m.group(0)}\"")
    opp.checks = credibility_checks(doc, opp)
    opp.confidence = _confidence(opp)
    opp.assessment = (
        "Deterministic evidence scan only — not a legitimacy verdict. "
        f"{len(opp.verified_facts)} verified fact(s), {len(opp.unverified_claims)} "
        f"unverified claim(s), {len(opp.risk_flags)} risk flag(s), "
        f"{len(opp.missing_information)} missing item(s). "
        "Confirm organizer identity, official channels and payout terms independently before applying or sending funds.")
    return opp


def credibility_checks(doc: SourceDoc, opp: Opportunity) -> list[Check]:
    checks: list[Check] = []
    if doc.url:
        https = doc.url.startswith("https://")
        checks.append(Check("HTTPS source", "pass" if https else "warn",
                            doc.url))
        host = urllib.parse.urlparse(doc.url).hostname or ""
        checks.append(Check("Recognizable host", "unknown",
                            f"Host is {host}; cross-check it against the organizer's official channels."))
    else:
        checks.append(Check("Source URL", "fail", "Pasted text only; nothing to verify."))
    checks.append(Check("Deadline stated", "pass" if opp.deadline else "warn",
                        opp.deadline or "No labelled deadline found."))
    checks.append(Check("Reward amount stated", "pass" if opp.rewards else "warn",
                        ", ".join(opp.rewards) or "No amount found."))
    checks.append(Check("Eligibility stated", "pass" if opp.eligibility else "warn",
                        opp.eligibility[0] if opp.eligibility else "Not stated."))
    checks.append(Check("Scam-pattern scan",
                        "fail" if opp.risk_flags else "pass",
                        "; ".join(opp.risk_flags) or "No known scam patterns matched."))
    checks.append(Check("Independent corroboration", "unknown",
                        "Not performed automatically; verify on organizer's official site/socials."))
    return checks


def _confidence(opp: Opportunity) -> str:
    score = (bool(opp.deadline) + bool(opp.rewards) + bool(opp.eligibility)
             + bool(opp.source_url)) - (2 if opp.risk_flags else 0)
    return "medium" if score >= 3 else "low"


# -------------------------------------------------------------- rendering ----
def report_markdown(opp: Opportunity, model_note: str) -> str:
    def bullets(items: list[str]) -> str:
        return "\n".join(f"- {i}" for i in items) if items else "- (none found)"
    checks = "\n".join(f"| {c.name} | {c.status} | {c.evidence} |" for c in opp.checks)
    return f"""# Opportunity Intelligence Report

**{opp.title}**
- Organization / host: {opp.organization}
- Source: {opp.source_url or '(pasted text)'}
- Deadline: {opp.deadline or 'not stated'}
- Rewards mentioned: {', '.join(opp.rewards) or 'not stated'}
- Confidence: {opp.confidence}
- Analysis mode: {model_note}

## Verified facts
{bullets(opp.verified_facts)}

## Unverified claims (source-stated only)
{bullets(opp.unverified_claims)}

## Eligibility
{bullets(opp.eligibility)}

## Application requirements
{bullets(opp.requirements)}

## Credibility checks
| Check | Status | Evidence |
|---|---|---|
{checks}

## Risk flags
{bullets(opp.risk_flags)}

## Missing information
{bullets(opp.missing_information)}

## Assessment
{opp.assessment}

> This report distinguishes verified facts from unverified claims. It is not
> financial advice and does not certify legitimacy. Human approval is required
> before publishing or acting on this report.
"""


def telegram_draft(opp: Opportunity) -> str:
    lines = [f"🔎 Opportunity check: {opp.title}"]
    if opp.deadline:
        lines.append(f"🗓 Deadline (source-stated): {opp.deadline}")
    if opp.rewards:
        lines.append(f"🏆 Rewards mentioned: {', '.join(opp.rewards[:3])} (unverified)")
    if opp.risk_flags:
        lines.append(f"⚠️ Risk flags: {len(opp.risk_flags)} — review before applying.")
    else:
        lines.append("✅ No scam patterns matched in the source text (not a legitimacy guarantee).")
    if opp.source_url:
        lines.append(f"🔗 Source: {opp.source_url}")
    lines.append("Full evidence report available. Verify via official channels before applying.")
    lines.append("— Draft only: requires human approval before posting.")
    return "\n".join(lines)


def to_dict(opp: Opportunity) -> dict:
    return asdict(opp)
