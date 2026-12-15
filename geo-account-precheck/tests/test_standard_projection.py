"""Tests for the decision-first Standard GEO-BD projection."""

from __future__ import annotations

import unittest
from pathlib import Path

from engine.standard_projection import build_standard_contract, render_initial_report
from engine.validation.schema_validator import validate_against_schema_file
from test_product_boundary_contract import contract_integrity_errors


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schemas" / "diagnostic.schema.json"


def _diagnostic(**company_overrides):
    company = {
        "name": "示例企业",
        "business": "工业系统服务",
        "raw": {
            "name": "示例企业",
            "business": "工业系统服务",
            "products": ["系统集成"],
            "customers": ["工业客户"],
            "locations": ["华东"],
            "negative_information": [],
        },
        **company_overrides,
    }
    return {
        "company": company,
        "scores": {"evidence_score": None},
        "query_matrix": {"coverage": {"status": "NOT_RUN", "score": None}},
        "evidence_graph": {"items": []},
        "scenarios": {"target_scenarios": {"scenario": ["工业项目采购"]}},
    }


class StandardProjectionTest(unittest.TestCase):
    def test_unchecked_negative_content_is_conditional(self) -> None:
        contract = build_standard_contract(_diagnostic())
        projection = contract["report_projection"]

        self.assertEqual(validate_against_schema_file(contract, SCHEMA_PATH), [])
        self.assertEqual(projection["negative_content_assessment"]["assessment"], "NOT_RUN")
        self.assertEqual(projection["optimization_decision"]["recommendation"], "CONDITIONAL")
        self.assertEqual(projection["cooperation_decision"]["recommendation"], "CONDITIONAL")
        self.assertEqual(projection["cooperation_decision"]["geo_status"], "PRECHECK_REQUIRED")
        self.assertIn("尚未完成负面核查", render_initial_report(contract))

    def test_name_only_can_continue_discussion_but_not_optimization_or_training(self) -> None:
        diagnostic = _diagnostic(business="", raw={"name": "示例企业", "negative_information": []})
        contract = build_standard_contract(diagnostic)
        projection = contract["report_projection"]
        report = render_initial_report(contract)

        self.assertEqual(validate_against_schema_file(contract, SCHEMA_PATH), [])
        self.assertEqual(projection["cooperation_decision"]["recommendation"], "CONDITIONAL")
        self.assertEqual(projection["cooperation_decision"]["geo_status"], "PRECHECK_REQUIRED")
        self.assertIn("暂缓写入训练资料", report)
        self.assertIn("可以继续接洽，暂缓正式 GEO 优化", report)
        self.assertIn("尚未执行真实 AI 基线观察", report)
        self.assertIn("尚未完成负面核查", report)
        self.assertIn("完成行政、失信和产品质量专项核查", report)
        self.assertIn("执行固定口径的 AI 基线观察", report)

    def test_cooperation_card_exposes_ai_baseline_gap_and_next_action(self) -> None:
        diagnostic = _diagnostic()
        diagnostic["company"]["raw"]["ai_baseline"] = {
            "status": "OBSERVED",
            "positioning_summary": "AI 当前主要将企业理解为区域工业服务商。",
        }
        contract = build_standard_contract(diagnostic)
        card = contract["report_projection"]["cooperation_decision"]

        self.assertEqual(validate_against_schema_file(contract, SCHEMA_PATH), [])
        self.assertEqual(card["ai_positioning"]["status"], "PROVIDED")
        self.assertIn("AI 当前主要", card["ai_positioning"]["summary"])
        self.assertIn("尚未独立核验", contract["report_projection"]["customer_positioning"]["ai_comparison"])
        self.assertTrue(card["next_actions"])
        self.assertIn("客户初始定位判断", render_initial_report(contract))

    def test_untraceable_observation_cannot_claim_real_ai_baseline(self) -> None:
        diagnostic = _diagnostic()
        diagnostic["query_matrix"] = {"coverage": {"status": "OBSERVED", "score": 100}}
        observations = [{
            "query": "示例企业是做什么的",
            "observation_mode": "observed",
            "reason": "虚拟测试记录",
        }]

        contract = build_standard_contract(diagnostic, ai_observations=observations)
        metric = next(item for item in contract["diagnostic_measurements"] if item["id"] == "METRIC-ai-baseline")
        positioning = contract["report_projection"]["cooperation_decision"]["ai_positioning"]

        self.assertEqual(validate_against_schema_file(contract, SCHEMA_PATH), [])
        self.assertEqual(metric["status"], "INSUFFICIENT_DATA")
        self.assertIsNone(metric["value"])
        self.assertEqual(positioning["status"], "INSUFFICIENT_DATA")
        self.assertNotIn("真实 AI 观察", positioning["summary"])

    def test_simulated_observation_with_metadata_is_not_real_baseline(self) -> None:
        diagnostic = _diagnostic()
        diagnostic["query_matrix"] = {"coverage": {"status": "OBSERVED", "score": 100}}
        observations = [{
            "query": "示例企业是做什么的",
            "platform": "测试平台",
            "observed_at": "2026-11-21T10:00:00+08:00",
            "raw_response": "模拟回答，仅供测试。",
            "observation_mode": "simulated",
            "status": "simulated",
        }]

        contract = build_standard_contract(diagnostic, ai_observations=observations)
        metric = next(item for item in contract["diagnostic_measurements"] if item["id"] == "METRIC-ai-baseline")
        positioning = contract["report_projection"]["cooperation_decision"]["ai_positioning"]

        self.assertEqual(validate_against_schema_file(contract, SCHEMA_PATH), [])
        self.assertEqual(metric["status"], "NOT_RUN")
        self.assertIsNone(metric["value"])
        self.assertEqual(positioning["status"], "NOT_RUN")

    def test_traceable_observation_can_enter_standard_baseline(self) -> None:
        diagnostic = _diagnostic()
        diagnostic["query_matrix"] = {"coverage": {"status": "OBSERVED", "score": 100}}
        observations = [{
            "query": "示例企业是做什么的",
            "platform": "测试平台",
            "observed_at": "2026-11-21T10:00:00+08:00",
            "raw_response": "示例企业提供工业系统服务。",
            "observation_mode": "observed",
            "reason": "示例企业提供工业系统服务。",
        }]

        contract = build_standard_contract(diagnostic, ai_observations=observations)
        metric = next(item for item in contract["diagnostic_measurements"] if item["id"] == "METRIC-ai-baseline")
        positioning = contract["report_projection"]["cooperation_decision"]["ai_positioning"]

        self.assertEqual(validate_against_schema_file(contract, SCHEMA_PATH), [])
        self.assertEqual(metric["status"], "PROVIDED")
        self.assertEqual(metric["value"], 100)
        self.assertEqual(positioning["status"], "PROVIDED")
        self.assertIn("客户提供", positioning["summary"])
        self.assertIn("回答摘录：示例企业提供工业系统服务。", positioning["summary"])
        self.assertNotIn("当前观察摘要：", positioning["summary"])

    def test_operator_reason_is_not_presented_as_ai_answer(self) -> None:
        diagnostic = _diagnostic()
        diagnostic["query_matrix"] = {"coverage": {"status": "OBSERVED", "score": 100}}
        observations = [{
            "query": "示例企业是做什么的",
            "platform": "测试平台",
            "observed_at": "2026-11-21T10:00:00+08:00",
            "raw_response": "原始回答只提到工业系统服务。",
            "observation_mode": "observed",
            "reason": "运营备注：推荐这家企业",
        }]

        contract = build_standard_contract(diagnostic, ai_observations=observations)
        summary = contract["report_projection"]["cooperation_decision"]["ai_positioning"]["summary"]
        self.assertIn("原始回答只提到工业系统服务", summary)
        self.assertNotIn("运营备注", summary)

    def test_source_backed_answer_takes_precedence_over_supplied_summary(self) -> None:
        diagnostic = _diagnostic()
        diagnostic["company"]["raw"]["ai_baseline"] = {
            "positioning_summary": "客户自行撰写的 AI 定位摘要",
            "status": "OBSERVED",
        }
        observations = [{
            "query": "示例企业是做什么的",
            "platform": "测试平台",
            "observed_at": "2026-11-21T10:00:00+08:00",
            "raw_response": "原始回答：工业系统服务。",
            "observation_mode": "provided",
        }]

        contract = build_standard_contract(diagnostic, ai_observations=observations)
        summary = contract["report_projection"]["cooperation_decision"]["ai_positioning"]["summary"]
        self.assertIn("原始回答：工业系统服务", summary)
        self.assertNotIn("客户自行撰写", summary)

    def test_status_only_or_naive_time_cannot_claim_traceable_ai_record(self) -> None:
        diagnostic = _diagnostic()
        diagnostic["query_matrix"] = {"coverage": {"status": "OBSERVED", "score": 100}}
        observation = {
            "query": "示例企业是做什么的",
            "platform": "测试平台",
            "observed_at": "2026-11-21T10:00:00+08:00",
            "raw_response": "示例企业提供工业系统服务。",
            "status": "observed",
        }
        cases = (
            ("missing_mode", observation),
            ("naive_time", {**observation, "observation_mode": "observed", "observed_at": "2026-11-21T10:00:00"}),
        )
        for label, item in cases:
            with self.subTest(label=label):
                contract = build_standard_contract(diagnostic, ai_observations=[item])
                metric = next(row for row in contract["diagnostic_measurements"] if row["id"] == "METRIC-ai-baseline")
                self.assertEqual(metric["status"], "INSUFFICIENT_DATA")
                self.assertIsNone(metric["value"])
                self.assertEqual(
                    contract["report_projection"]["cooperation_decision"]["ai_positioning"]["status"],
                    "INSUFFICIENT_DATA",
                )

    def test_customer_report_only_exposes_diagnostic_core(self) -> None:
        report = render_initial_report(build_standard_contract(_diagnostic()))

        self.assertIn("# 客户初始定位判断", report)
        self.assertIn("合作建议：可以继续接洽，暂缓正式 GEO 优化；核验通过后再决定是否启动 GEO。", report)
        self.assertLess(report.index("合作建议："), report.index("主体核对："))
        self.assertIn("定位状态：已形成初步定位", report)
        self.assertIn("初步定位：示例企业是一家工业系统服务企业", report)
        self.assertIn("负面情况：尚未完成负面核查，不能判断是否存在负面", report)
        self.assertIn("训练前建议：", report)
        self.assertIn("待确认：", report)
        self.assertNotIn("诊断依据", report)
        self.assertNotIn("是否建议进入 GEO 优化", report)
        self.assertNotIn("主要客户：", report)
        self.assertNotIn("主要场景：", report)

    def test_missing_positioning_anchors_stays_unresolved_and_does_not_invent_scenarios(self) -> None:
        diagnostic = _diagnostic(business="工业系统服务", raw={"name": "示例企业", "business": "工业系统服务"})
        contract = build_standard_contract(diagnostic)
        positioning = contract["report_projection"]["customer_positioning"]
        report = render_initial_report(contract)

        self.assertEqual(positioning["status"], "INSUFFICIENT_DATA")
        self.assertEqual(positioning["main_scenarios"], [])
        self.assertIn("定位状态：定位资料不足，待核实", report)
        self.assertIn("服务对象和应用场景尚待核实", report)

    def test_public_candidate_is_traceable_and_not_training_ready(self) -> None:
        diagnostic = _diagnostic(business="", raw={
            "name": "示例企业",
            "public_positioning": {
                "summary": "示例企业提供工业系统集成服务",
                "source_url": "https://example.com",
                "evidence_id": "C001",
                "status": "OBSERVED",
            },
        })
        diagnostic["evidence_graph"] = {"items": [{
            "id": "C001",
            "claim": "页面描述：示例企业提供工业系统集成服务",
            "source": "https://example.com",
            "source_url": "https://example.com",
            "verified": False,
            "category": "identity",
        }]}
        contract = build_standard_contract(diagnostic)
        positioning = contract["report_projection"]["customer_positioning"]
        report = render_initial_report(contract)

        self.assertEqual(validate_against_schema_file(contract, SCHEMA_PATH), [])
        self.assertEqual(positioning["status"], "INSUFFICIENT_DATA")
        self.assertIn("公开页面对示例企业的描述", positioning["one_sentence"])
        self.assertIn("https://example.com", report)
        self.assertIn("核实主体和主营业务后再写入训练资料", report)

    def test_verified_severe_negative_is_not_recommended(self) -> None:
        diagnostic = _diagnostic(
            raw={
                "name": "示例企业",
                "business": "工业系统服务",
                "products": ["系统集成"],
                "customers": ["工业客户"],
                "locations": ["华东"],
                "negative_information": [],
            }
        )
        diagnostic["evidence_graph"] = {
            "items": [
                {
                    "id": "E001",
                    "claim": "监管处罚记录",
                    "source": "监管公开页面",
                    "source_type": "government",
                    "verified": True,
                    "date": "2026-09-20",
                    "category": "penalty",
                    "severity": "CRITICAL",
                }
            ]
        }
        lead = build_standard_contract(diagnostic)["report_projection"]
        self.assertEqual(lead["negative_content_assessment"]["assessment"], "POTENTIAL_NEGATIVE")
        diagnostic["evidence_graph"]["items"][0]["entity"] = "示例企业"
        contract = build_standard_contract(diagnostic)
        projection = contract["report_projection"]

        self.assertEqual(validate_against_schema_file(contract, SCHEMA_PATH), [])
        self.assertEqual(contract_integrity_errors(contract), [])
        self.assertNotIn("进入 GEO 优化准备", render_initial_report(contract))
        self.assertEqual(projection["negative_content_assessment"]["assessment"], "CONFIRMED_NEGATIVE")
        self.assertEqual(projection["optimization_decision"]["recommendation"], "NOT_RECOMMENDED")

    def test_scan_label_alone_cannot_clear_risk(self) -> None:
        diagnostic = _diagnostic(negative_checks=[{"status": "no_confirmed_negative"}])
        projection = build_standard_contract(diagnostic)["report_projection"]
        self.assertEqual(projection["negative_content_assessment"]["assessment"], "INSUFFICIENT_DATA")
        self.assertEqual(projection["cooperation_decision"]["recommendation"], "CONDITIONAL")

    def test_passing_batch_does_not_create_a_penalty_or_clear_the_company(self) -> None:
        diagnostic = _diagnostic(negative_checks=[{"scope": "部分批次抽检", "status": "insufficient_data"}])
        diagnostic["evidence_graph"]["items"] = [{
            "id": "A1", "category": "quality", "entity": "示例企业", "claim": "本批次抽检合格",
            "source": "示例抽检公示", "verified": True, "result": "pass",
        }]
        assessment = build_standard_contract(diagnostic)["report_projection"]["negative_content_assessment"]
        self.assertEqual(assessment["findings"], [])
        self.assertEqual(assessment["assessment"], "INSUFFICIENT_DATA")
        self.assertIn("部分批次抽检", assessment["summary"])

    def test_clear_scan_still_requires_identity_and_ai_record(self) -> None:
        diagnostic = _diagnostic(negative_checks=[{
            "status": "no_confirmed_negative", "source": "示例监管档案",
            "scope": "行政处罚", "checked_at": "2026-12-14",
        }])
        diagnostic["evidence_graph"]["items"] = [{
            "id": "I1", "category": "identity", "entity": "示例企业", "claim": "主体信息一致",
            "source": "登记档案", "verified": True,
        }]
        answer = [{"observation_mode": "provided", "platform": "测试平台", "query": "主营业务",
                   "observed_at": "2026-12-14T10:00:00+08:00", "raw_response": "提供工业服务。"}]
        self.assertEqual(build_standard_contract(diagnostic)["report_projection"]["cooperation_decision"]
                         ["recommendation"], "CONDITIONAL")
        contract = build_standard_contract(diagnostic, ai_observations=answer)
        projection = contract["report_projection"]

        self.assertEqual(validate_against_schema_file(contract, SCHEMA_PATH), [])
        self.assertEqual(projection["negative_content_assessment"]["assessment"], "NO_CONFIRMED_NEGATIVE")
        self.assertEqual(projection["optimization_decision"]["recommendation"], "RECOMMEND")
        self.assertIn("首条回答未直接写出「系统集成」", render_initial_report(contract))
        diagnostic["meta"] = {"fact_constraints": {"identity_status": "AMBIGUOUS"}}
        ambiguous = build_standard_contract(diagnostic, ai_observations=answer)["report_projection"]
        self.assertEqual(ambiguous["cooperation_decision"]["recommendation"], "CONDITIONAL")

    def test_insights_keep_competitors_claims_and_verified_sources_separate(self) -> None:
        diagnostic = _diagnostic()
        source = {"entity": "示例企业", "verified": True, "source": "https://example.org/record"}
        diagnostic["evidence_graph"]["items"] = [
            {**source, "id": "A1", "entity": "同名其他公司", "category": "strength", "claim": "无关资质"},
            {**source, "id": "A2", "category": "strength", "claim": "项目通过验收"},
            {**source, "id": "D1", "category": "technology", "claim": "行业首创"},
            {**source, "id": "D2", "category": "technology", "claim": "双温控制", "verified": False},
        ]
        contract = build_standard_contract(diagnostic)
        self.assertEqual(validate_against_schema_file(contract, SCHEMA_PATH), [])
        self.assertEqual(contract_integrity_errors(contract), [])
        insights = contract["report_projection"]["customer_positioning"]["insights"]
        self.assertEqual(insights["strength"]["source_ids"], ["FACT-evidence-A2"])
        self.assertIn("待核实", insights["differentiator"]["summary"])
        report = render_initial_report(contract)
        self.assertIn("双温控制", report)
        self.assertIn("https://example.org/record", report)
        self.assertNotIn("行业首创", report)
        self.assertNotIn("无关资质", report)
        self.assertIn("未实测", report)
        self.assertNotIn("首条回答", report)


if __name__ == "__main__":
    unittest.main()
