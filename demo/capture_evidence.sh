#!/usr/bin/env bash
# Capture REAL execution evidence for the demo video + docs.
# Prereq: ollama serve running, llama3.2:3b pulled, openminion setup done.
set -u
cd "$(dirname "$0")/.."
mkdir -p demo/evidence output
{
  echo "\$ opp-intel --diagnostics"
  .venv/bin/opp-intel --diagnostics
  echo
  echo "\$ openminion doctor --check-turn"
  .venv/bin/openminion doctor --check-turn 2>&1 | head -30
  echo
  echo "\$ ollama list"
  ollama list
} > demo/evidence/diagnostics.txt 2>&1

echo "== sample run (approve yes) =="
.venv/bin/opp-intel --file examples/sample_opportunity.txt --approve yes \
  --session-id opp-intel-demo --timeout 900 --out output/sample > demo/evidence/run_sample.txt 2>&1
echo "exit=$?" >> demo/evidence/run_sample.txt

echo "== scam run (approve no = approval deny path) =="
.venv/bin/opp-intel --file examples/scam_opportunity.txt --approve no \
  --session-id opp-intel-demo-scam --timeout 900 --out output/scam > demo/evidence/run_scam.txt 2>&1
echo "exit=$?" >> demo/evidence/run_scam.txt
cp demo/evidence/run_scam.txt demo/evidence/approval.txt
echo "files in output/scam (report.json must be ABSENT: save was denied):" >> demo/evidence/approval.txt
ls output/scam >> demo/evidence/approval.txt 2>&1

echo "== live URL run: hackathon page =="
.venv/bin/opp-intel --url https://docs-v2.cortensor.network/ecosystem/hackathon-5/ \
  --approve yes --session-id opp-intel-demo-url --timeout 900 --out output/url \
  > demo/evidence/run_url.txt 2>&1
echo "exit=$?" >> demo/evidence/run_url.txt

.venv/bin/python - <<'PY'
import json, pathlib
for name in ("sample", "url"):
    p = pathlib.Path(f"output/{name}/run_result.json")
    if p.exists():
        d = json.loads(p.read_text())
        a = d["analysis"]
        lines = [f"title: {a.get('title')}", f"organization: {a.get('organization')}",
                 f"deadline: {a.get('deadline')}", f"rewards: {a.get('rewards')}",
                 f"confidence: {a.get('confidence')}", "", "verified_facts:"]
        lines += [f"  - {x}" for x in a.get("verified_facts", [])[:4]]
        lines += ["", "unverified_claims:"]
        lines += [f"  - {x}" for x in a.get("unverified_claims", [])[:4]]
        lines += ["", "risk_flags:"]
        lines += [f"  - {x}" for x in a.get("risk_flags", [])[:5]] or ["  - (none)"]
        lines += ["", "missing_information:"]
        lines += [f"  - {x}" for x in a.get("missing_information", [])[:4]]
        lines += ["", f"assessment: {a.get('assessment','')}", "",
                  "telegram_draft:", a.get("telegram_draft", "")]
        pathlib.Path(f"demo/evidence/report_excerpt_{name}.txt").write_text("\n".join(lines))
print("excerpts done")
PY
cp demo/evidence/report_excerpt_sample.txt demo/evidence/report_excerpt.txt 2>/dev/null || true

echo "== tests =="
.venv/bin/python -m unittest discover -s tests -v > demo/evidence/tests.txt 2>&1
echo "exit=$?" >> demo/evidence/tests.txt
tail -5 demo/evidence/tests.txt
ls -la demo/evidence/
