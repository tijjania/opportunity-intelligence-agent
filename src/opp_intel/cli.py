"""CLI: research an opportunity, gate saving behind human approval."""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from .agent import AgentUnavailable, provider_env_present, run_agent, run_deterministic, sdk_version
from .core import FetchError


def _approval(mode: str):
    def cb(tool_name: str, args: dict, approval_id: str) -> bool:
        print(f"\n[approval requested] tool={tool_name} approval_id={approval_id}")
        print(f"  args preview: {str(args)[:300]}")
        if mode == "yes":
            print("  -> approved (--approve yes)"); return True
        if mode == "no":
            print("  -> denied (--approve no); action will not run"); return False
        return input("  Allow this exact action? [yes/no] ").strip().lower() in {"y", "yes"}
    return cb


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="opp-intel",
        description="Opportunity Intelligence Agent — Powered by OpenMinion")
    src = p.add_mutually_exclusive_group()
    src.add_argument("--url", help="Opportunity URL to research")
    src.add_argument("--text", help="Pasted opportunity description")
    src.add_argument("--file", help="File containing an opportunity description")
    p.add_argument("--offline", action="store_true",
                   help="Deterministic evidence scan only (NOT model-backed)")
    p.add_argument("--approve", choices=["ask", "yes", "no"], default="ask",
                   help="Human approval for the save_report write tool")
    p.add_argument("--session-id", default="opportunity-intel-demo")
    p.add_argument("--config", help="Path to OpenMinion agents.json")
    p.add_argument("--model", help='Model override, e.g. "openrouter:openai/gpt-4.1-mini"')
    p.add_argument("--timeout", type=float, default=1200.0)
    p.add_argument("--typed", action="store_true",
                   help="Use SDK typed output_type (best with larger/hosted models)")
    p.add_argument("--out", default="output", help="Output directory")
    p.add_argument("--diagnostics", action="store_true", help="Print diagnostics and exit")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

    if args.diagnostics:
        try:
            print(f"openminion SDK: {sdk_version()}")
        except AgentUnavailable as exc:
            print(f"openminion SDK: NOT INSTALLED ({exc})")
        print("provider keys present (names only):",
              {k: v for k, v in provider_env_present().items() if v} or "none")
        print("Configure a provider: openminion setup --provider <id> --model <model> --no-chat")
        print("Verify:               openminion doctor --check-turn")
        return 0

    if args.url:
        source, is_url = args.url, True
    elif args.text:
        source, is_url = args.text, False
    elif args.file:
        source, is_url = Path(args.file).read_text(), False
    else:
        p.error("one of --url, --text, --file is required (or --diagnostics)")

    out = Path(args.out)
    try:
        if args.offline:
            result = run_deterministic(source, is_url=is_url)
            out.mkdir(parents=True, exist_ok=True)
            (out / "report.json").write_text(json.dumps(result, indent=2))
            (out / "report.md").write_text(result["report_markdown"])
            (out / "telegram_draft.txt").write_text(result["telegram_draft"])
        else:
            result = run_agent(source, is_url=is_url, session_id=args.session_id,
                               approval=_approval(args.approve),
                               config_path=args.config, model=args.model,
                               timeout_seconds=args.timeout, out_dir=out, typed=args.typed)
            out.mkdir(parents=True, exist_ok=True)
            (out / "run_result.json").write_text(json.dumps(result, indent=2, default=str))
    except (FetchError, AgentUnavailable) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result["analysis"], indent=2, default=str)[:4000])
    print(f"\nMode: {result['mode']}\nOutputs in: {out}/")
    print("Telegram draft is NOT posted. Human approval required before publishing.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
