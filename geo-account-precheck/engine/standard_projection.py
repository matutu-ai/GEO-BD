"""Build the decision-first Standard GEO-BD projection from a Legacy result."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .common import is_unknown, listify
from .positioning_insights import brief, positioning_insights


DECISION_LABELS = {
    "RECOMMEND": "建议优化",
    "CONDITIONAL": "谨慎优化，先处理阻塞因素",
    "NOT_RECOMMENDED": "暂不建议优化",
    "NOT_RUN": "暂不能判断",
    "INSUFFICIENT_DATA": "资料不足，暂不能判断",
}

COOPERATION_LABELS = {
    "PROCEED": "可以继续合作",
    "CONDITIONAL": "可以继续接洽，暂缓正式 GEO 优化",
    "DO_NOT_PROCEED": "暂不建议合作",
    "NOT_RUN": "暂不能判断是否合作",
    "INSUFFICIENT_DATA": "资料不足，暂不能判断是否合作",
}

GEO_STATUS_LABELS = {
    "READY": "适合进入正式 GEO 优化",
    "PRECHECK_REQUIRED": "核验通过后再决定是否启动 GEO",
    "NOT_READY": "暂不适合进入正式 GEO 优化",
    "NOT_RUN": "尚未完成 GEO 前置判断",
    "INSUFFICIENT_DATA": "GEO 前置资料不足",
}

POSITIONING_LABELS = {
    "INFERRED": "已形成初步定位",
    "INSUFFICIENT_DATA": "定位资料不足，待核实",
    "UNKNOWN": "尚未形成定位",
}

NEGATIVE_LABELS = {
    "CONFIRMED_NEGATIVE": "已确认负面",
    "POTENTIAL_NEGATIVE": "存在待核验负面线索",
    "NO_CONFIRMED_NEGATIVE": "已核查，未发现已确认负面",
    "NOT_RUN": "尚未执行负面核查",
    "INSUFFICIENT_DATA": "已尝试但证据不足",
}

NEGATIVE_CATEGORIES = {
    "complaint",
    "litigation",
    "negative",
    "penalty",
    "quality",
    "reputation",
    "regulatory",
}


def build_standard_contract(
    diagnostic: dict[str, Any], *, ai_observations: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    """Project a Legacy diagnostic into the decision-first Standard contract.

    The adapter deliberately does not recalculate Legacy scores or claim that an
    empty negative-information field means that no negative content exists.
    """

    company = diagnostic.get("company") or {}
    raw = company.get("raw") if isinstance(company.get("raw"), dict) else {}
    constraints = (diagnostic.get("meta") or {}).get("fact_constraints") or raw.get("constraints") or {}
    identity_status = str(constraints.get("identity_status") or raw.get("identity_status") or "UNKNOWN").upper()
    input_observations = ai_observations if ai_observations is not None else raw.get("ai_observations") or []
    traceable_observations = _traceable_ai_observations(input_observations)
    candidate_count = sum(
        1 for item in input_observations
        if isinstance(item, dict)
        and str(item.get("observation_mode") or item.get("status") or "").lower() in {"observed", "provided"}
    )
    name = str(company.get("name") or raw.get("name") or "").strip()
    if not name:
        name = "待核实企业"

    facts: list[dict[str, Any]] = []
    evidence_verification: list[dict[str, Any]] = []
    evidence_items = list((diagnostic.get("evidence_graph") or {}).get("items") or [])

    def add_fact(
        fact_id: str,
        predicate: str,
        value: Any,
        *,
        status: str = "PROVIDED",
        source_ids: list[str] | None = None,
        notes: str | None = None,
    ) -> str:
        existing = {item["id"] for item in facts}
        if fact_id in existing:
            return fact_id
        if status == "UNKNOWN":
            value = None
            source_ids = []
        facts.append(
            {
                "id": fact_id,
                "subject": name,
                "predicate": predicate,
                "value": value,
                "status": status,
                "source_ids": list(source_ids or []),
                "observed_at": None,
                "notes": notes,
            }
        )
        return fact_id

    base_fact_id = add_fact(
        "FACT-company-name",
        "名称",
        name if name != "待核实企业" else None,
        status="PROVIDED" if name != "待核实企业" else "UNKNOWN",
        source_ids=["SOURCE-input-company-name"] if name != "待核实企业" else [],
    )

    field_values = {
        "business": company.get("business") or raw.get("business"),
        "industry": company.get("industry") or raw.get("industry"),
        "products": raw.get("products"),
        "services": raw.get("services"),
        "customers": company.get("customers") or raw.get("customers"),
        "locations": company.get("locations") or raw.get("locations"),
        "website": raw.get("website"),
        "brands": raw.get("brands"),
        "cases": raw.get("cases"),
        "certificates": raw.get("certificates"),
        "patents": raw.get("patents"),
        "differentiators": raw.get("differentiators"),
        "application_scenarios": raw.get("application_scenarios"),
    }
    field_fact_ids: dict[str, str] = {}
    for field, value in field_values.items():
        values = listify(value)
        if not values:
            continue
        field_fact_ids[field] = add_fact(
            f"FACT-company-{field}",
            {
                "business": "主营业务",
                "industry": "行业",
                "products": "产品",
                "services": "服务",
                "customers": "主要客户",
                "locations": "地域",
                "website": "客户提供网址",
                "brands": "品牌",
                "cases": "交付案例",
                "certificates": "资质",
                "patents": "专利",
                "differentiators": "特色线索",
                "application_scenarios": "业务场景",
            }[field],
            values if len(values) > 1 else values[0],
            source_ids=[f"SOURCE-input-{field}"],
        )

    ai_ids = [
        add_fact(f"FACT-ai-answer-{index}", "客户提供的 AI 回答", item,
                 source_ids=[f"SOURCE-ai-answer-{index}"])
        for index, item in enumerate(traceable_observations, 1)
    ]
    business_evidence = []
    identity_ids = []
    evidence_fact_ids: list[str] = []
    evidence_ids: list[str] = []
    negative_evidence: list[dict[str, Any]] = []
    observed_evidence_ids = set(listify(raw.get("observed_evidence_ids")))
    for index, item in enumerate(evidence_items, start=1):
        evidence_id = str(item.get("id") or f"E{index:03d}")
        claim = str(item.get("claim") or "").strip()
        if not claim:
            continue
        entity = str(item.get("entity") or "").strip()
        if entity and entity != name:
            continue
        source = str(item.get("source_url") or item.get("source") or "").strip()
        verified = bool(item.get("verified") is True and source and entity == name
                        and not item.get("conflicts_with"))
        category = str(item.get("category") or "").strip().lower()
        source_id = f"SOURCE-evidence-{evidence_id}"
        fact_id = add_fact(
            f"FACT-evidence-{evidence_id}",
            "公开证据主张",
            claim,
            status=(
                "VERIFIED" if verified
                else "OBSERVED" if source and (
                    evidence_id in observed_evidence_ids or str(item.get("status") or "").upper() == "OBSERVED"
                )
                else "PROVIDED"
            ),
            source_ids=[source_id],
            notes=source or None,
        )
        evidence_fact_ids.append(fact_id)
        verification_status = "VERIFIED" if verified else "INSUFFICIENT_DATA" if source else "UNKNOWN"
        evidence_verification.append(
            {
                "id": f"EVID-{evidence_id}",
                "fact_id": fact_id,
                "status": verification_status,
                "method": "读取输入材料中的证据记录及其来源字段",
                "source_ids": [source_id] if source else [],
                "conclusion": "来源已标注并完成输入级核验" if verification_status == "VERIFIED" else "存在证据记录，但尚未完成独立核验",
                "conflicts": list(item.get("conflicts_with") or []),
            }
        )
        evidence_ids.append(f"EVID-{evidence_id}")
        record = {**item, "category": category, "verified": verified, "claim": claim, "source": source,
                  "fact_id": fact_id, "evidence_id": f"EVID-{evidence_id}"}
        if category == "quality" and item.get("result") in {"pass", "合格"} and not item.get("negative_signal"):
            continue  # A passing batch supports neither a negative finding nor an all-clear.
        if category in NEGATIVE_CATEGORIES or item.get("negative_signal"):
            negative_evidence.append(record)
        elif category == "evidence" and ("negative" in claim.lower() or "负面" in claim):
            negative_evidence.append({**record, "verified": False})
        elif category == "identity" and verified:
            identity_ids.append(fact_id)
        elif entity == name and source:
            business_evidence.append(record)

    negative_values = listify(raw.get("negative_information"))
    negative_fact_ids: list[str] = []
    for index, value in enumerate(negative_values, start=1):
        negative_fact_ids.append(
            add_fact(
                f"FACT-negative-input-{index}",
                "负面信息线索",
                value,
                source_ids=[f"SOURCE-input-negative-{index}"],
            )
        )

    negative_checks = diagnostic.get("negative_checks") or company.get("negative_checks") or raw.get("negative_checks") or []
    negative_checks = negative_checks if isinstance(negative_checks, list) else []
    negative_checks = [item for item in negative_checks if isinstance(item, dict)]
    check_ids = [
        add_fact(f"FACT-check-{index}", "负面核查记录", item, source_ids=[f"SOURCE-check-{index}"])
        for index, item in enumerate(negative_checks, 1)
    ]
    assessment, negative_status, findings, negative_source_ids = _negative_assessment(
        negative_values,
        negative_evidence,
        negative_checks,
        negative_fact_ids,
        check_ids or [base_fact_id],
    )

    if identity_status not in {"AMBIGUOUS", "POSSIBLE_MATCH"}:
        identity_status = "VERIFIED" if identity_ids else "UNKNOWN"
    identity_fact = add_fact("FACT-identity-review", "主体核对状态", identity_status,
                             status="UNKNOWN" if identity_status == "UNKNOWN" else "PROVIDED",
                             source_ids=["SOURCE-input-identity"])
    public_candidate = raw.get("public_positioning") if isinstance(raw.get("public_positioning"), dict) else {}
    candidate_evidence = next(
        (
            item for item in evidence_items
            if (not item.get("entity") or item["entity"] == name)
            and str(item.get("id") or "") == str(public_candidate.get("evidence_id") or "")
            and str(item.get("source_url") or item.get("source") or "") == str(public_candidate.get("source_url") or "")
            and str(public_candidate.get("summary") or "") in str(item.get("claim") or "")
        ),
        None,
    )
    public_summary = str(public_candidate.get("summary") or "").strip() if candidate_evidence else ""
    public_url = str(public_candidate.get("source_url") or "").strip() if public_summary else ""
    public_fact_id = (
        add_fact(
            "FACT-public-positioning",
            "公开页面业务描述",
            public_summary,
            status="OBSERVED",
            source_ids=[f"SOURCE-evidence-{public_candidate['evidence_id']}"],
            notes="页面出现目标企业名称；页面描述仍需核对主体归属和业务真实性。",
        )
        if public_summary and public_url else None
    )

    position_source_ids = list(
        dict.fromkeys(
            [
                identity_fact,
                *identity_ids,
                field_fact_ids.get("brands"),
                field_fact_ids.get("application_scenarios"),
                field_fact_ids.get("business"),
                field_fact_ids.get("industry"),
                field_fact_ids.get("products"),
                field_fact_ids.get("services"),
                field_fact_ids.get("customers"),
                field_fact_ids.get("locations"),
                public_fact_id,
                base_fact_id,
            ]
        )
    )
    position_source_ids = [item for item in position_source_ids if item]
    business = str(field_values.get("business") or "").strip()
    products = listify(field_values.get("products"))
    services = listify(field_values.get("services"))
    customers = listify(field_values.get("customers"))
    locations = listify(field_values.get("locations"))
    core_business = _dedupe(([business] if business else []) + products + services)[:5]
    scenarios = listify(raw.get("application_scenarios"))
    has_offer = bool(products or services or field_values.get("industry"))
    has_audience_or_context = bool(customers or scenarios)
    position_status = "INFERRED" if business and has_offer and has_audience_or_context else "INSUFFICIENT_DATA"
    if position_status == "INFERRED":
        one_sentence = f"{name}是一家{business}企业"
        if products or services:
            one_sentence += "，主要提供" + "、".join(_dedupe(products + services)[:3])
    elif business:
        offers = "、".join(_dedupe(products + services)[:3])
        detail = f"，产品或服务包括{offers}" if offers else ""
        one_sentence = f"{name}初步可定位为{business}企业{detail}，服务对象和应用场景尚待核实"
    elif public_summary:
        one_sentence = f"公开页面对{name}的描述：{public_summary[:100]}"
    else:
        one_sentence = f"{name}的核心业务尚待进一步核实"

    brands = _dedupe(listify(field_values.get("brands")))[:2]
    one_sentence = brief(one_sentence, 155)
    measurements: list[dict[str, Any]] = []
    evidence_score = (diagnostic.get("scores") or {}).get("evidence_score")
    if isinstance(evidence_score, (int, float)) and evidence_fact_ids:
        measurements.append(
            {
                "id": "METRIC-evidence-coverage",
                "name": "证据覆盖度",
                "value": evidence_score,
                "unit": "percent",
                "status": "INFERRED",
                "fact_ids": evidence_fact_ids,
                "evidence_ids": evidence_ids,
                "basis": "沿用输入证据记录的覆盖度，不在投影层重新评分。",
            }
        )
    else:
        measurements.append(
            {
                "id": "METRIC-evidence-coverage",
                "name": "证据覆盖度",
                "value": None,
                "unit": "percent",
                "status": "INSUFFICIENT_DATA",
                "fact_ids": [base_fact_id],
                "evidence_ids": [],
                "basis": "当前没有足够的可追溯证据记录。",
            }
        )

    coverage = (diagnostic.get("query_matrix") or {}).get("coverage") or {}
    coverage_status = str(coverage.get("status") or "NOT_RUN").upper()
    if (
        coverage_status not in {"OBSERVED", "PROVIDED"}
        or coverage.get("score") is None
        or not traceable_observations
        or len(traceable_observations) != candidate_count
    ):
        missing_provenance = candidate_count > len(traceable_observations)
        measurements.append(
            {
                "id": "METRIC-ai-baseline",
                "name": "AI 基线观察",
                "value": None,
                "unit": "percent",
                "status": "INSUFFICIENT_DATA" if missing_provenance else "NOT_RUN",
                "fact_ids": [base_fact_id],
                "evidence_ids": [],
                "basis": (
                    "AI 观察缺少平台、问句、时间或原始回答存档，不能采用输入中的覆盖值。"
                    if missing_provenance else "没有可追溯的真实 AI 观察记录，不能推断 AI 提及、推荐或引用表现。"
                ),
            }
        )
    else:
        measurements.append(
            {
                "id": "METRIC-ai-baseline",
                "name": "AI 基线观察",
                "value": coverage.get("score"),
                "unit": "percent",
                "status": "PROVIDED",
                "fact_ids": ai_ids,
                "evidence_ids": [],
                "basis": "输入记录带平台、问句、时间和回答存档，但来源尚未独立核验。",
            }
        )

    negative_fact_refs = [ref for ref in negative_source_ids if ref.startswith("FACT-")]
    judgments = [
        {
            "id": "JUDGMENT-customer-positioning",
            "statement": one_sentence,
            "status": "INFERRED",
            "source_fact_ids": position_source_ids,
            "source_metric_ids": [],
            "basis": "根据企业名称、主营业务、产品/服务及客户场景资料形成定位投影。",
            "confidence": 0.8 if business else 0.3,
        },
        {
            "id": "JUDGMENT-negative-content",
            "statement": _negative_judgment_statement(assessment),
            "status": "INFERRED",
            "source_fact_ids": negative_fact_refs or position_source_ids,
            "source_metric_ids": [],
            "basis": "根据负面信息输入、负面证据记录和负面核查状态形成判断。",
            "confidence": 0.9 if assessment == "CONFIRMED_NEGATIVE" else 0.5,
        },
    ]

    insights = positioning_insights(facts, business_evidence, judgments, position_source_ids,
                                    assessment, traceable_observations, ai_ids, identity_status)
    decision = _optimization_decision(
        assessment,
        position_status,
        findings,
        negative_source_ids or position_source_ids,
        position_source_ids,
        identity_status,
        ai_ids,
    )
    decision_source_ids = list(dict.fromkeys(decision["source_ids"]))
    judgments.append(
        {
            "id": "JUDGMENT-optimization-readiness",
            "statement": decision["summary"],
            "status": "INFERRED",
            "source_fact_ids": [item for item in decision_source_ids if item.startswith("FACT-")],
            "source_metric_ids": [item for item in decision_source_ids if item.startswith("METRIC-")],
            "basis": "根据负面内容状态、客户定位证据和诊断数据完整度判断是否适合进入 GEO 优化。",
            "confidence": 0.85 if decision["recommendation"] in {"RECOMMEND", "NOT_RECOMMENDED"} else 0.55,
        }
    )

    root_causes: list[dict[str, Any]] = []
    prescriptions: list[dict[str, Any]] = []
    if assessment in {"NOT_RUN", "INSUFFICIENT_DATA", "POTENTIAL_NEGATIVE"}:
        root_causes.append(
            {
                "id": "ROOT-negative-check-incomplete",
                "statement": "负面内容核查尚未形成足够的可追溯结论。",
                "status": "INFERRED",
                "judgment_ids": ["JUDGMENT-negative-content"],
                "basis": "负面判断仍处于未执行、数据不足或待核验状态。",
            }
        )
        prescriptions.append(
            {
                "id": "PRESCRIPTION-complete-negative-check",
                "statement": "先完成负面内容专项核查，并记录平台、时间、来源和核验结论。",
                "status": "INFERRED",
                "root_cause_ids": ["ROOT-negative-check-incomplete"],
                "priority": "P0",
                "expected_outcome": "能够区分已确认负面、待核验线索和已核查未发现。",
                "verification_method": "复核负面核查记录及其来源链。",
                "handoff_to": "GEO",
            }
        )

    if position_status != "INFERRED":
        root_causes.append(
            {
                "id": "ROOT-positioning-insufficient",
                "statement": "客户核心定位缺少足够业务、客户或场景事实支撑。",
                "status": "INFERRED",
                "judgment_ids": ["JUDGMENT-customer-positioning"],
                "basis": "当前输入无法完整确认客户是谁、服务谁以及主要应用场景。",
            }
        )
        prescriptions.append(
            {
                "id": "PRESCRIPTION-complete-positioning-facts",
                "statement": "补齐主营业务、客户类型、应用场景和代表性案例，再进入内容优化。",
                "status": "INFERRED",
                "root_cause_ids": ["ROOT-positioning-insufficient"],
                "priority": "P1",
                "expected_outcome": "形成可复核的一句话客户定位。",
                "verification_method": "由客户资料和公开来源交叉复核定位字段。",
                "handoff_to": "GEO",
            }
        )

    basis = [
        {"statement": f"客户定位：{one_sentence}", "source_ids": position_source_ids},
        {"statement": f"负面内容判断：{NEGATIVE_LABELS[assessment]}", "source_ids": negative_source_ids or position_source_ids},
        {"statement": decision["summary"], "source_ids": decision_source_ids},
    ]
    if evidence_ids:
        basis.append({"statement": f"已有 {len(evidence_ids)} 条输入证据记录，核验状态需逐条区分。", "source_ids": evidence_ids})
    if len(basis) < 3:
        basis.append({"statement": "当前资料量不足，结论需在补充核查后复评。", "source_ids": [base_fact_id]})

    ai_positioning = _ai_positioning(
        raw, traceable_observations, candidate_count, ai_ids or position_source_ids
    )
    if public_summary:
        identity_summary = "公开页面出现客户全称，页面与公司主体的归属仍待核实。"
        training_guidance = "该页面描述仅作定位候选；核实主体和主营业务后再写入训练资料。"
    else:
        identity_summary = "尚未取得能与客户全称对应的业务页面。"
        training_guidance = "缺少可核对的业务定位，暂缓写入训练资料。"
    if business and not public_summary:
        training_guidance = "客户提供的业务资料可作定位候选；核对公开来源后再写入训练资料。"
    if identity_status == "VERIFIED":
        identity_summary = "已有与客户全称对应的主体核验记录。"
        training_guidance = "仅采用已核对的业务事实，产品特色和比较性说法需单独举证。"
    elif identity_status == "AMBIGUOUS":
        identity_summary = "名称或主体存在歧义，品牌归属待核实。"
        training_guidance = "暂缓写入训练资料，先排除同名或关联企业。"
    if assessment == "CONFIRMED_NEGATIVE":
        training_guidance = "先核对负面事件和处理结果，暂缓写入推广资料。"
    if ai_positioning["status"] in {"NOT_RUN", "INSUFFICIENT_DATA", "PROVIDED"}:
        ai_comparison = (
            "当前仅有客户提供的 AI 资料，尚未独立核验，暂不能判断定位是否准确。"
            if ai_positioning["status"] == "PROVIDED"
            else "尚未执行真实 AI 定位观察，暂不能比较 AI 理解与客户定位。"
        )
    elif not business and not public_summary:
        ai_comparison = "缺少可核对的客户业务定位，暂不能判断 AI 描述是否准确。"
    elif business and business in ai_positioning["summary"]:
        ai_comparison = "AI 描述包含客户提供的主营业务词；具体业务和主体仍需按来源复核。"
    else:
        ai_comparison = "当前 AI 描述与现有业务线索尚不能直接核对，需人工确认是否存在定位偏差。"
    cooperation = _cooperation_decision(
        decision,
        assessment,
        position_status,
        ai_positioning,
        identity_status,
        base_fact_id,
        position_source_ids or [base_fact_id],
        negative_source_ids or position_source_ids or [base_fact_id],
    )

    return {
        "contract_version": "1.0.0",
        "meta": {
            "diagnostic_id": f"standard-{name.lower().replace(' ', '-')}",
            "engine": "GEO-BD",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "status": decision["status"],
            "input_snapshot_id": None,
            "notes": ["由 Legacy 诊断结果投影生成；不重新计算 Legacy Score。"],
        },
        "facts": facts,
        "evidence_verification": evidence_verification,
        "diagnostic_measurements": measurements,
        "judgments": judgments,
        "root_causes": root_causes,
        "prescriptions": prescriptions,
        "report_projection": {
            "source_contract_version": "1.0.0",
            "status": decision["status"],
            "title": "客户定位与负面内容诊断",
            "customer_positioning": {
                "status": position_status,
                "one_sentence": one_sentence,
                "core_business": core_business,
                "main_customers": customers[:5],
                "brands": brands,
                "insights": insights,
                "main_scenarios": scenarios[:5],
                "identity_summary": identity_summary,
                "source_urls": [public_url] if public_url else [],
                "ai_comparison": ai_comparison,
                "training_guidance": training_guidance,
                "source_ids": position_source_ids,
            },
            "negative_content_assessment": {
                "status": negative_status,
                "assessment": assessment,
                "summary": _negative_summary(assessment, findings, negative_checks),
                "findings": findings[:5],
                "source_ids": negative_source_ids or position_source_ids,
            },
            "optimization_decision": decision,
            "cooperation_decision": cooperation,
            "diagnostic_basis": basis[:5],
        },
    }


def render_initial_report(contract: dict[str, Any]) -> str:
    """Render the concise customer-facing decision report.

    The full Standard contract remains available for traceability, but the
    customer-facing output only exposes the final diagnostic core.
    """

    projection = contract["report_projection"]
    positioning = projection["customer_positioning"]
    negative = projection["negative_content_assessment"]
    cooperation = projection["cooperation_decision"]
    company_name = next(
        (
            str(item.get("value"))
            for item in contract.get("facts", [])
            if item.get("id") == "FACT-company-name" and item.get("value")
        ),
        "待核实企业",
    )
    insights = positioning.get("insights", {})
    lines = [
        "# 客户初始定位判断",
        "",
        f"**{company_name}**",
        "",
        f"**合作建议：{COOPERATION_LABELS[cooperation['recommendation']]}；{GEO_STATUS_LABELS[cooperation['geo_status']]}。**",
        "",
        f"负面情况：{negative['summary']}",
    ]
    for finding in negative["findings"][:3]:
        label = "已确认" if finding["status"] == "VERIFIED" else "待核实"
        level = {"LOW": "低", "MEDIUM": "中", "HIGH": "高", "CRITICAL": "重大"}[finding["severity"]]
        meta = " · ".join(filter(None, [label, level, finding.get("platform"), finding.get("published_at")]))
        source = finding.get("source") or ""
        link = f" [查看依据]({source})" if source.startswith(("http://", "https://")) else ""
        if source and not link:
            meta += f" · {brief(source, 32)}"
        lines.append(f"- {meta}｜{brief(finding['description'])}{link}")
    lines.extend(["", "## 企业定位", "",
                  f"- 主体核对：{positioning.get('identity_summary') or '待核实'}",
                  f"- 定位状态：{POSITIONING_LABELS.get(positioning['status'], '定位待核实')}",
                  f"- 初步定位：{positioning['one_sentence']}"])
    for label, key in (("品牌线索", "brands"), ("服务对象", "main_customers"), ("业务场景", "main_scenarios")):
        if positioning.get(key):
            lines.append(f"- {label}：{brief('、'.join(positioning[key]))}")
    for url in positioning.get("source_urls", []):
        lines.append(f"- 定位依据：<{url}>")
    for key, label in (("strength", "企业实力"), ("differentiator", "差异化线索")):
        if key in insights:
            item = insights[key]
            link = f" [查看依据]({item['source_url']})" if item.get("source_url") else ""
            lines.append(f"- {label}：{item['summary']}{link}")
    lines.extend(["", "## GEO 优化判断", "", f"- AI 当前理解：{cooperation['ai_positioning']['summary']}"])
    if positioning.get("ai_comparison") and cooperation["ai_positioning"]["status"] != "NOT_RUN":
        lines.append(f"- 交叉判断：{positioning['ai_comparison']}")
    if "geo_opportunity" in insights:
        lines.append(f"- 优化机会：{insights['geo_opportunity']['summary']}")
    if positioning.get("training_guidance"):
        lines.append(f"- 训练前建议：{positioning['training_guidance']}")
    lines.extend(["", "**待确认：**", ""])
    lines.extend(f"- {item['action']}" for item in cooperation["next_actions"][:3])

    return "\n".join(lines).rstrip() + "\n"


def _traceable_ai_observations(observations: Any) -> list[dict[str, Any]]:
    if not isinstance(observations, list):
        return []
    traceable = []
    for item in observations:
        if not isinstance(item, dict):
            continue
        mode = str(item.get("observation_mode") or "").lower()
        if mode not in {"observed", "provided"}:
            continue
        if not all(str(item.get(key) or "").strip() for key in ("platform", "query", "observed_at")):
            continue
        try:
            observed_at = datetime.fromisoformat(str(item["observed_at"]).replace("Z", "+00:00"))
        except ValueError:
            continue
        if observed_at.tzinfo is None:
            continue
        answer = str(item.get("raw_response") or "").strip()
        snapshot = str(item.get("snapshot_id") or "").strip()
        response_url = str(item.get("response_url") or "").strip()
        if not (answer or snapshot or response_url.startswith(("https://", "http://"))):
            continue
        if snapshot.startswith("mock:") or response_url.startswith("mock:"):
            continue
        traceable.append(item)
    return traceable


def _ai_positioning(
    raw: dict[str, Any],
    observations: list[dict[str, Any]],
    candidate_count: int,
    source_ids: list[str],
) -> dict[str, Any]:
    baseline = raw.get("ai_baseline") if isinstance(raw.get("ai_baseline"), dict) else {}
    supplied_summary = str(baseline.get("positioning_summary") or "").strip()
    if observations:
        answer = " ".join(str(observations[0].get("raw_response") or "").split())
        detail = f"回答摘录：{answer[:180]}" if answer else "有回答存档，但尚无可展示的原文"
        status = "PROVIDED"
        summary = f"客户提供 {len(observations)} 条带来源的 AI 回答（待核验）；{detail}"
    elif supplied_summary:
        status = "PROVIDED"
        summary = f"客户提供的 AI 定位摘要（待核实）：{brief(supplied_summary, 150)}"
    elif candidate_count:
        status = "INSUFFICIENT_DATA"
        summary = "已提供 AI 观察线索，但缺少平台、问句、时间或原始回答存档，暂不能确认当前 AI 定位。"
    else:
        status = "NOT_RUN"
        summary = "尚未执行真实 AI 基线观察（未实测）。"
    return {"status": status, "summary": summary, "source_ids": list(dict.fromkeys(source_ids))}


def _cooperation_decision(
    decision: dict[str, Any],
    assessment: str,
    position_status: str,
    ai_positioning: dict[str, Any],
    identity_status: str,
    base_fact_id: str,
    position_source_ids: list[str],
    negative_source_ids: list[str],
) -> dict[str, Any]:
    recommendation_map = {
        "RECOMMEND": ("PROCEED", "READY"),
        "NOT_RECOMMENDED": ("DO_NOT_PROCEED", "NOT_READY"),
        "CONDITIONAL": ("CONDITIONAL", "PRECHECK_REQUIRED"),
        "NOT_RUN": ("NOT_RUN", "NOT_RUN"),
        "INSUFFICIENT_DATA": ("INSUFFICIENT_DATA", "INSUFFICIENT_DATA"),
    }
    recommendation, geo_status = recommendation_map.get(
        decision.get("recommendation"),
        ("INSUFFICIENT_DATA", "INSUFFICIENT_DATA"),
    )
    source_ids = list(dict.fromkeys((decision.get("source_ids") or []) + position_source_ids + negative_source_ids))
    blockers = list(decision.get("blocking_factors") or [])
    next_actions: list[dict[str, Any]] = []

    if identity_status in {"POSSIBLE_MATCH", "AMBIGUOUS"}:
        blockers.append(
            {
                "statement": "客户主体、官网和经营信息还需要进一步对应确认。",
                "impact": "HIGH" if identity_status == "AMBIGUOUS" else "MEDIUM",
                "source_ids": position_source_ids,
            }
        )
        next_actions.append(
            {
                "action": "核对法定主体、官网、地址、品牌名及主营业务",
                "reason": "避免把同名或关联企业的信息误归到目标客户",
                "source_ids": position_source_ids,
            }
        )
    elif identity_status in {"", "UNKNOWN"}:
        next_actions.append(
            {
                "action": "核对法定主体、官网或公开业务资料及主营业务",
                "reason": "避免将同名企业或无关页面用于客户定位和业务判断",
                "source_ids": position_source_ids,
            }
        )

    if position_status != "INFERRED" and identity_status not in {"", "UNKNOWN", "POSSIBLE_MATCH", "AMBIGUOUS"}:
        next_actions.append(
            {
                "action": "确认主推产品或服务、目标客户及采购场景",
                "reason": "形成后续训练可核对的一句话定位",
                "source_ids": position_source_ids,
            }
        )

    if assessment in {"NOT_RUN", "INSUFFICIENT_DATA", "POTENTIAL_NEGATIVE"}:
        next_actions.append(
            {
                "action": "完成行政、失信和产品质量专项核查",
                "reason": "核实负面线索的来源、主体和影响范围",
                "source_ids": negative_source_ids,
            }
        )

    if ai_positioning["status"] in {"NOT_RUN", "INSUFFICIENT_DATA"}:
        next_actions.append(
            {
                "action": "执行固定口径的 AI 基线观察",
                "reason": "确认 AI 当前如何理解客户、产品和服务对象",
                "source_ids": ai_positioning["source_ids"],
            }
        )

    if assessment == "CONFIRMED_NEGATIVE":
        next_actions = [{"action": "复核已确认负面的影响和处理结果，再决定是否继续接洽",
                         "reason": "已确认的风险优先于推广机会", "source_ids": negative_source_ids}]
    elif ai_positioning["status"] == "PROVIDED":
        next_actions.append({"action": "核对 AI 回答原文、平台、时间及对应问句",
                             "reason": "区分提供的资料与独立实测", "source_ids": ai_positioning["source_ids"]})

    if recommendation == "PROCEED":
        next_actions.append(
            {
                "action": "确认合作范围并进入 GEO 优化准备",
                "reason": "当前主体、定位和负面核查已达到下一阶段条件",
                "source_ids": source_ids or [base_fact_id],
            }
        )

    unique_blockers: list[dict[str, Any]] = []
    seen_blockers: set[str] = set()
    for item in blockers:
        statement = str(item.get("statement") or "").strip()
        if statement and statement not in seen_blockers:
            seen_blockers.add(statement)
            unique_blockers.append(item)

    if recommendation == "PROCEED":
        summary = "已有主体、定位、负面核查与 AI 记录，可核对原始材料并确认合作范围。"
    elif recommendation == "DO_NOT_PROCEED":
        summary = "当前存在较高合作风险，暂不建议承接正式 GEO 优化项目。"
    elif recommendation == "CONDITIONAL":
        summary = "可以继续接洽，暂缓正式 GEO 优化。" + decision["summary"]
    else:
        summary = "当前缺少可核对的业务定位，先确认客户主体和主营业务，再判断是否适合合作或进入 GEO 优化。"

    return {
        "status": decision.get("status") or "INSUFFICIENT_DATA",
        "recommendation": recommendation,
        "geo_status": geo_status,
        "summary": summary,
        "ai_positioning": ai_positioning,
        "blocking_factors": unique_blockers[:5],
        "next_actions": next_actions[:5],
        "source_ids": source_ids or [base_fact_id],
    }


def _negative_assessment(
    negative_values: list[str],
    negative_evidence: list[dict[str, Any]],
    negative_checks: list[dict[str, Any]],
    negative_fact_ids: list[str],
    check_ids: list[str],
) -> tuple[str, str, list[dict[str, Any]], list[str]]:
    if negative_evidence:
        findings = [_finding_from_evidence(item) for item in negative_evidence]
        findings.sort(key=lambda row: (row["status"] == "VERIFIED",
                                      row["severity"] in {"HIGH", "CRITICAL"}), reverse=True)
        sources = list(dict.fromkeys([item["fact_id"] for item in negative_evidence] + [item["evidence_id"] for item in negative_evidence]))
        if any(item.get("verified") for item in negative_evidence):
            return "CONFIRMED_NEGATIVE", "VERIFIED", findings, sources
        return "POTENTIAL_NEGATIVE", "OBSERVED", findings, sources
    elif negative_values:
        findings = [
            {
                "id": f"NEG-INPUT-{index}",
                "title": "客户提供的负面线索",
                "description": value,
                "severity": "MEDIUM",
                "status": "PROVIDED",
                "source_ids": [negative_fact_ids[index - 1]],
            }
            for index, value in enumerate(negative_values, start=1)
        ]
        return "POTENTIAL_NEGATIVE", "PROVIDED", findings, negative_fact_ids

    if negative_checks:
        check_statuses = {str(item.get("status") or "").strip().lower() for item in negative_checks}
        if check_statuses == {"not_run"}:
            return "NOT_RUN", "NOT_RUN", [], check_ids
        complete = all(
            str(item.get("scope") or "").strip() and str(item.get("checked_at") or item.get("date") or "").strip()
            and (item.get("source") or item.get("source_url") or item.get("source_urls"))
            for item in negative_checks
        )
        if complete and check_statuses.issubset({"clear", "no_confirmed_negative"}):
            return "NO_CONFIRMED_NEGATIVE", "PROVIDED", [], check_ids
        return "INSUFFICIENT_DATA", "INSUFFICIENT_DATA", [], check_ids
    return "NOT_RUN", "NOT_RUN", [], check_ids


def _finding_from_evidence(item: dict[str, Any]) -> dict[str, Any]:
    severity = str(item.get("severity") or "MEDIUM").upper()
    if severity not in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}:
        severity = "MEDIUM"
    return {
        "id": f"NEG-{item.get('id', 'EVID')}",
        "title": str(item.get("title") or "公开负面内容"),
        "description": brief(str(item.get("claim") or "存在负面内容记录"), 495),
        "severity": severity,
        "status": "VERIFIED" if item.get("verified") else "OBSERVED",
        "platform": item.get("platform") or item.get("source_type"),
        "source": item.get("source") or None,
        "published_at": item.get("date") or None,
        "source_ids": [item["fact_id"], item["evidence_id"]],
    }


def _optimization_decision(
    assessment: str,
    position_status: str,
    findings: list[dict[str, Any]],
    negative_source_ids: list[str],
    position_source_ids: list[str],
    identity_status: str,
    ai_ids: list[str],
) -> dict[str, Any]:
    sources = list(dict.fromkeys(negative_source_ids + position_source_ids + ai_ids))
    if assessment == "CONFIRMED_NEGATIVE":
        confirmed = [item for item in findings if item["status"] == "VERIFIED"]
        severe = any(item["severity"] in {"HIGH", "CRITICAL"} for item in confirmed)
        recommendation = "NOT_RECOMMENDED" if severe or len(confirmed) >= 2 else "CONDITIONAL"
        status = "INFERRED"
        summary = "已确认存在负面内容，建议先完成风险处置，再决定是否投入 GEO 优化。"
        factors = [
            {
                "statement": "已确认的负面内容可能削弱品牌信任、AI 推荐和引用效果。",
                "impact": "CRITICAL" if severe else "HIGH",
                "source_ids": negative_source_ids,
            }
        ]
    elif assessment == "POTENTIAL_NEGATIVE":
        recommendation = "CONDITIONAL"
        status = "INFERRED"
        summary = "存在待核验负面线索，暂不建议直接进入完整 GEO 优化。"
        factors = [
            {
                "statement": "负面线索尚未完成独立核验，优化前需要先确认其真实性和影响范围。",
                "impact": "HIGH",
                "source_ids": negative_source_ids,
            }
        ]
    elif assessment in {"NOT_RUN", "INSUFFICIENT_DATA"}:
        recommendation = "CONDITIONAL"
        status = "INSUFFICIENT_DATA"
        summary = "负面内容核查尚未完成，当前不能直接判断是否值得投入 GEO 优化。"
        factors = [
            {
                "statement": "负面内容核查未执行或证据不足。",
                "impact": "HIGH",
                "source_ids": negative_source_ids,
            }
        ]
    elif position_status != "INFERRED":
        recommendation = "CONDITIONAL"
        status = "INSUFFICIENT_DATA"
        summary = "负面核查未发现已确认负面，但客户核心定位证据不足，建议先补齐定位资料。"
        factors = [
            {
                "statement": "客户主营业务、客户或场景信息不足，暂不能形成稳定优化方向。",
                "impact": "MEDIUM",
                "source_ids": position_source_ids,
            }
        ]
    elif identity_status != "VERIFIED" or not ai_ids:
        recommendation = "CONDITIONAL"
        status = "INSUFFICIENT_DATA"
        summary = ("先核对企业主体与品牌归属。" if identity_status != "VERIFIED"
                   else "缺少可追溯的 AI 回答，先记录优化前的实际表现。")
        factors = [{"statement": summary, "impact": "HIGH", "source_ids": position_source_ids}]
    else:
        recommendation = "RECOMMEND"
        status = "INFERRED"
        summary = "当前未发现已确认负面，客户定位和基础证据具备进入 GEO 优化的条件。"
        factors = []
    return {
        "status": status,
        "recommendation": recommendation,
        "summary": summary,
        "blocking_factors": factors,
        "source_ids": sources or position_source_ids,
    }


def _negative_judgment_statement(assessment: str) -> str:
    return f"负面内容状态为：{NEGATIVE_LABELS[assessment]}。"


def _negative_summary(assessment: str, findings: list[dict[str, Any]], checks: list[dict[str, Any]]) -> str:
    if assessment == "CONFIRMED_NEGATIVE":
        count = sum(item["status"] == "VERIFIED" for item in findings)
        return f"已确认 {count} 条负面记录，需要先评估风险处置。"
    if assessment == "POTENTIAL_NEGATIVE":
        return f"存在待核验负面线索，共 {len(findings)} 条，尚未完成独立核验。"
    if assessment == "NOT_RUN":
        return "尚未完成负面核查，不能判断是否存在负面。"
    scopes = _dedupe([str(item.get("scope") or "") for item in checks
                      if str(item.get("status") or "").lower() != "not_run"])
    scope = brief("、".join(scopes), 100) if scopes else "所列范围"
    if assessment == "NO_CONFIRMED_NEGATIVE":
        return f"根据提供的核查记录，在「{scope}」范围内未发现已确认负面。"
    return f"已尝试核查「{scope}」，现有证据不足，暂不能判断。"


def _dedupe(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        value = str(value or "").strip()
        if value and not is_unknown(value) and value not in result:
            result.append(value)
    return result
