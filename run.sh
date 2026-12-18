#!/usr/bin/env bash
# Working example: real model-backed run via OpenMinion + local Ollama.
set -euo pipefail
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt -e .
.venv/bin/opp-intel --diagnostics
.venv/bin/opp-intel --file examples/sample_opportunity.txt --approve ask --timeout 1200 --out output
