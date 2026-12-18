import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from opp_intel.core import FetchError, doc_from_text, extract, fetch_url, report_markdown, telegram_draft
from opp_intel.agent import run_deterministic

SAMPLE = Path(__file__).resolve().parents[1].joinpath("examples/sample_opportunity.txt").read_text()
SCAM = Path(__file__).resolve().parents[1].joinpath("examples/scam_opportunity.txt").read_text()

class TestExtraction(unittest.TestCase):
    def test_deadline_and_rewards(self):
        opp = extract(doc_from_text(SAMPLE))
        self.assertEqual(opp.deadline, "December 18, 2026")
        self.assertTrue(any("1,150" in r for r in opp.rewards))
        self.assertTrue(opp.eligibility)
    def test_scam_flags(self):
        opp = extract(doc_from_text(SCAM))
        self.assertGreaterEqual(len(opp.risk_flags), 4)
        self.assertEqual(opp.confidence, "low")
    def test_missing_info_flagged(self):
        opp = extract(doc_from_text("A mystery opportunity with no details at all here."))
        self.assertTrue(opp.missing_information)
        self.assertIsNone(opp.deadline)
    def test_report_distinguishes_claims(self):
        md = report_markdown(extract(doc_from_text(SAMPLE)), "test")
        for s in ["Verified facts", "Unverified claims", "Risk flags", "not\n> financial advice"]:
            self.assertIn(s.replace("\n> ", " "), md.replace("\n> ", " "))
    def test_telegram_is_draft(self):
        self.assertIn("human approval", telegram_draft(extract(doc_from_text(SAMPLE))))
    def test_empty_text_rejected(self):
        with self.assertRaises(FetchError): doc_from_text("   ")
    def test_invalid_url_rejected(self):
        for u in ["notaurl", "ftp://example.com", "http://"]:
            with self.assertRaises(FetchError): fetch_url(u)
    def test_ssrf_loopback_refused(self):
        with self.assertRaises(FetchError): fetch_url("http://127.0.0.1:11434/")
    def test_offline_mode_labelled_not_model(self):
        r = run_deterministic(SAMPLE, is_url=False)
        self.assertIn("NOT model-backed", r["mode"])
        self.assertIn("telegram_draft", r)

class TestSdkIntegration(unittest.TestCase):
    """Real SDK tests — skipped (not faked) when SDK/model unavailable."""
    def test_sdk_imports(self):
        try:
            from openminion import Agent, ProviderError, TurnTimeoutError, tool  # noqa
        except ImportError:
            self.skipTest("openminion not installed in this environment")
    def test_real_model_run(self):
        import os
        if not os.environ.get("OPP_INTEL_LIVE_MODEL"):
            self.skipTest("set OPP_INTEL_LIVE_MODEL=1 with a configured provider for the real model test")
        from opp_intel.agent import run_agent
        approvals = []
        def approve(tool_name, args, approval_id):
            approvals.append(tool_name)
            return False  # deny the write; analysis must still return
        result = run_agent(SAMPLE, is_url=False, session_id="opp-intel-test",
                           approval=approve, timeout_seconds=600)
        self.assertEqual(result["mode"], "openminion-model-backed")
        self.assertTrue(result["analysis"]["title"])
        self.assertIsNotNone(result["evidence"])  # forced research tool ran
        self.assertIn("December 18, 2026", str(result["evidence"]))

if __name__ == "__main__":
    unittest.main()
