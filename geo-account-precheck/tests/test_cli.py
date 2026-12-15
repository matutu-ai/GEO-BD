"""CLI acceptance tests for the V2 diagnostic entry points."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUN_DIAGNOSTIC = ROOT / "scripts" / "run_diagnostic.py"
RUN_INITIAL_DIAGNOSTIC = ROOT / "scripts" / "run_initial_diagnostic.py"
VALIDATE_DIAGNOSTIC = ROOT / "scripts" / "validate_diagnostic.py"
SAMPLE = ROOT / "tests" / "fixtures" / "sample_company.json"
LEGACY_SCHEMA = ROOT / "schemas" / "diagnostic-legacy.schema.json"


def _run(script: Path, *args: str) -> subprocess.CompletedProcess[str]:
    if script == RUN_DIAGNOSTIC:
        args = ("--legacy-ack", *args)
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def validate_report_json(path: Path) -> list[str]:
    report = json.loads(path.read_text(encoding="utf-8"))
    sys.path.insert(0, str(ROOT))
    from engine.validation.schema_validator import validate_against_schema_file

    return validate_against_schema_file(report, ROOT / "schemas" / "report.schema.json")


class RunDiagnosticCliTest(unittest.TestCase):
    def test_template_prints_valid_input_json(self) -> None:
        result = _run(RUN_DIAGNOSTIC, "--template")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        for key in ("company", "materials", "ai_observations", "competitors", "evidence", "issues", "keyword_directions"):
            self.assertIn(key, data)

    def test_sample_run_writes_markdown_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            md_path = Path(tmp) / "diagnostic.md"
            json_path = Path(tmp) / "diagnostic.json"
            result = _run(
                RUN_DIAGNOSTIC,
                "--input",
                str(SAMPLE),
                "--output",
                str(md_path),
                "--json",
                str(json_path),
                "--offline",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("GEO Score:", result.stdout)
            self.assertIn("Top P", result.stdout)
            self.assertIn("Evidence:", result.stdout)
            self.assertIn("AI Test:", result.stdout)
            self.assertTrue(md_path.exists())
            self.assertTrue(json_path.exists())
            self.assertIn("# GEO诊断报告", md_path.read_text(encoding="utf-8"))
            report = json.loads(json_path.read_text(encoding="utf-8"))
            for key in ("meta", "entity", "ai_cognition", "query_matrix", "competitors", "evidence_graph", "scores"):
                self.assertIn(key, report)
            validation = _run(
                VALIDATE_DIAGNOSTIC,
                "--input",
                str(json_path),
                "--schema",
                str(LEGACY_SCHEMA),
            )
            self.assertEqual(validation.returncode, 0, validation.stderr)
            self.assertIn("VALIDATION_OK", validation.stdout)

    def test_report_level_all_writes_three_reports_and_two_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "all"
            result = _run(
                RUN_DIAGNOSTIC,
                "--input",
                str(SAMPLE),
                "--offline",
                "--report-level",
                "all",
                "--output",
                str(out_dir),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            executive = (out_dir / "executive.md").read_text(encoding="utf-8")
            operational = (out_dir / "operational.md").read_text(encoding="utf-8")
            technical = (out_dir / "technical.md").read_text(encoding="utf-8")
            self.assertIn("# GEO诊断报告", executive)
            self.assertIn("# GEO Operational Report", operational)
            self.assertIn("# GEO Diagnostic Report", technical)
            report_path = out_dir / "report.json"
            diagnostic_path = out_dir / "diagnostic.json"
            self.assertTrue(report_path.exists())
            self.assertTrue(diagnostic_path.exists())
            errors = validate_report_json(report_path)
            self.assertEqual(errors, [])

    def test_report_level_all_honors_custom_json_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "all"
            custom_diagnostic = Path(tmp) / "custom-diagnostic.json"
            custom_report = Path(tmp) / "custom-report.json"
            result = _run(
                RUN_DIAGNOSTIC,
                "--input",
                str(SAMPLE),
                "--offline",
                "--report-level",
                "all",
                "--output",
                str(out_dir),
                "--json",
                str(custom_diagnostic),
                "--report-json",
                str(custom_report),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(custom_diagnostic.exists())
            self.assertTrue(custom_report.exists())
            self.assertFalse((out_dir / "diagnostic.json").exists())
            self.assertFalse((out_dir / "report.json").exists())

    def test_summary_only_prints_console_summary(self) -> None:
        result = _run(RUN_DIAGNOSTIC, "--input", str(SAMPLE), "--summary", "--offline")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("GEO Score:", result.stdout)
        self.assertIn("Top P", result.stdout)
        self.assertNotIn("# GEO Diagnostic Report", result.stdout)

    def test_needs_input_writes_checklist(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            needs_path = Path(tmp) / "needs-input.md"
            result = _run(RUN_DIAGNOSTIC, "--input", str(SAMPLE), "--needs-input", str(needs_path), "--offline")
            self.assertEqual(result.returncode, 0, result.stderr)
            checklist = needs_path.read_text(encoding="utf-8")
            self.assertIn("# 需要补充的资料", checklist)
            self.assertIn("- 企业字段：", checklist)

    def test_markdown_flag_writes_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            md_path = Path(tmp) / "by-markdown-flag.md"
            result = _run(
                RUN_DIAGNOSTIC,
                "--input",
                str(SAMPLE),
                "--legacy-report",
                "--markdown",
                str(md_path),
                "--offline",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("GEO Score:", result.stdout)
            self.assertIn("## 19 Unknown / Missing Data", md_path.read_text(encoding="utf-8"))

    def test_missing_input_returns_usage_error(self) -> None:
        result = _run(RUN_DIAGNOSTIC)
        self.assertEqual(result.returncode, 2)
        self.assertIn("--input is required", result.stderr)

    def test_check_returns_nonzero_for_empty_data(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            input_path = Path(tmp) / "empty.json"
            input_path.write_text("{}", encoding="utf-8")
            result = _run(RUN_DIAGNOSTIC, "--input", str(input_path), "--check")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("DIAGNOSTIC_INSUFFICIENT_DATA", result.stderr)
            self.assertIn("Data Quality", result.stderr)

    def test_check_rejects_virtual_sample_as_complete_ai_data(self) -> None:
        result = _run(RUN_DIAGNOSTIC, "--input", str(SAMPLE), "--check", "--offline")
        self.assertEqual(result.returncode, 1)
        self.assertIn("DIAGNOSTIC_INSUFFICIENT_DATA", result.stderr)
        self.assertIn("没有真实 AI 观察结果", result.stderr)

    def test_check_accepts_explicit_observation_test_record(self) -> None:
        payload = json.loads(SAMPLE.read_text(encoding="utf-8"))
        payload["ai_observations"][0].update({
            "platform": "测试平台",
            "observed_at": "2026-11-21T10:00:00+08:00",
            "raw_response": "示例冷库设备公司提供冷库设备工程服务。",
            "observation_mode": "observed",
            "status": "observed",
            "reason": "示例回答仅用于测试显式观察记录的处理路径",
        })
        with tempfile.TemporaryDirectory() as tmp:
            input_path = Path(tmp) / "explicit-observation.json"
            input_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            result = _run(RUN_DIAGNOSTIC, "--input", str(input_path), "--check", "--offline")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_standard_initial_report_does_not_promote_virtual_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            contract_path = Path(tmp) / "standard.json"
            result = _run(
                RUN_INITIAL_DIAGNOSTIC, "--input", str(SAMPLE), "--offline", "--json", str(contract_path)
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            contract = json.loads(contract_path.read_text(encoding="utf-8"))
        positioning = contract["report_projection"]["cooperation_decision"]["ai_positioning"]
        metric = next(item for item in contract["diagnostic_measurements"] if item["id"] == "METRIC-ai-baseline")
        self.assertEqual(positioning["status"], "NOT_RUN")
        self.assertEqual(metric["status"], "NOT_RUN")
        self.assertIsNone(metric["value"])
        self.assertIn("尚未执行真实 AI 基线观察", result.stdout)

    def test_initial_card_carries_scan_log_and_severity_through_legacy_pipeline(self) -> None:
        payload = {"company": {"name": "示例公司", "brands": ["示例牌"]},
                   "negative_checks": [{"status": "not_found", "scope": "抽检"}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            first = _run(RUN_INITIAL_DIAGNOSTIC, "--offline", "--input", str(path))
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertIn("已尝试核查", first.stdout)
            self.assertIn("抽检", first.stdout)
            payload["evidence"] = [
                {"id": "R1", "entity": "示例公司", "category": "penalty", "severity": "CRITICAL",
                 "source": "监管公示", "verified": True, "claim": "虚构测试处罚"},
                {"id": "A1", "entity": "示例公司", "category": "strength",
                 "source": "验收记录", "verified": True, "claim": "项目通过验收"},
            ]
            path.write_text(json.dumps(payload), encoding="utf-8")
            second = _run(RUN_INITIAL_DIAGNOSTIC, "--offline", "--input", str(path))
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertIn("暂不建议合作", second.stdout)
            self.assertIn("监管公示", second.stdout)
            self.assertIn("项目通过验收", second.stdout)
            self.assertNotIn("确认合作范围", second.stdout)

    def test_validate_detects_invalid_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            report_path = Path(tmp) / "bad.json"
            report_path.write_text('{"not": "enough"}', encoding="utf-8")
            result = _run(VALIDATE_DIAGNOSTIC, "--input", str(report_path))
            self.assertEqual(result.returncode, 1)
            self.assertIn("VALIDATION_ERROR", result.stderr)


if __name__ == "__main__":
    unittest.main()
