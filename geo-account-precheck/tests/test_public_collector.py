from __future__ import annotations

import unittest

from engine.public_collector import collect_public_inputs
from engine.pipeline import DiagnosticPipeline
from engine.standard_projection import build_standard_contract, render_initial_report
from engine.validation.schema_validator import validate_against_schema_file
from pathlib import Path


SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schemas" / "diagnostic.schema.json"


class PublicCollectorTest(unittest.TestCase):
    def test_offline_name_only_keeps_checks_unrun(self) -> None:
        data = collect_public_inputs("示例企业", offline=True)

        self.assertEqual(data["collection"]["status"], "NOT_RUN")
        self.assertEqual(data["evidence"], [])
        self.assertTrue(all(item["status"] == "not_run" for item in data["negative_checks"]))

    def test_website_page_becomes_observed_evidence_not_verified_fact(self) -> None:
        def fake_fetch(url: str, timeout: float) -> tuple[int, str, str]:
            return 200, "text/html", "<title>示例管材</title><meta name='description' content='市政管材生产'>"

        data = collect_public_inputs(
            "示例企业",
            website="https://example.com",
            offline=False,
            fetch=fake_fetch,
        )

        self.assertEqual(data["collection"]["status"], "OBSERVED")
        self.assertEqual(data["constraints"]["identity_status"], "UNKNOWN")
        self.assertEqual(data["evidence"][0]["status"], "OBSERVED")
        self.assertFalse(data["evidence"][0]["verified"])
        self.assertIn("市政管材生产", data["evidence"][0]["claim"])
        self.assertNotIn("public_positioning", data["company"])

    def test_matching_name_and_description_create_only_observed_candidate(self) -> None:
        def fake_fetch(url: str, timeout: float) -> tuple[int, str, str]:
            return 200, "text/html", (
                "<title>示例企业</title>"
                "<meta name='description' content='示例企业提供工业系统集成服务'>"
            )

        data = collect_public_inputs(
            "示例企业", website="https://example.com", offline=False, fetch=fake_fetch
        )

        self.assertEqual(data["constraints"]["identity_status"], "POSSIBLE_MATCH")
        self.assertEqual(data["company"]["public_positioning"]["status"], "OBSERVED")
        self.assertFalse(data["evidence"][0]["verified"])
        self.assertEqual(data["evidence"][0]["source_type"], "unknown")

        diagnostic = DiagnosticPipeline(offline=True, research_mode="offline").run(data)
        contract = build_standard_contract(diagnostic)
        report = render_initial_report(contract)
        self.assertEqual(validate_against_schema_file(contract, SCHEMA_PATH), [])
        self.assertEqual(
            next(item for item in contract["facts"] if item["id"] == "FACT-evidence-C001")["status"],
            "OBSERVED",
        )
        self.assertIn("公开页面对示例企业的描述", report)
        self.assertIn("核实主体和主营业务后再写入训练资料", report)

    def test_strong_negative_signal_becomes_potential_negative_only(self) -> None:
        def fake_fetch(url: str, timeout: float) -> tuple[int, str, str]:
            return 200, "text/html", "<title>质量公告</title><p>产品质量监督抽查不合格，正在复核。</p>"

        data = collect_public_inputs(
            "示例企业",
            source_urls=["https://example.com/quality"],
            offline=False,
            fetch=fake_fetch,
        )

        negative_evidence = [item for item in data["evidence"] if item.get("negative_signal")]
        self.assertEqual(len(negative_evidence), 1)
        self.assertEqual(negative_evidence[0]["category"], "quality")
        self.assertFalse(negative_evidence[0]["verified"])
        quality_check = next(item for item in data["negative_checks"] if item["scope"] == "产品质量监督抽查")
        self.assertEqual(quality_check["status"], "potential_negative")


if __name__ == "__main__":
    unittest.main()
