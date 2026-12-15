"""Evidence selection and business judgments for the Standard intake card."""

from __future__ import annotations

import re
from typing import Any

from .common import ABSOLUTE_PATTERNS, is_unknown

STRENGTHS = {"strength", "experience", "authoritativeness", "certificate", "certification", "patent"}
DIFFERENCES = {"differentiator", "technology", "expertise"}
# Strong comparative or health claims need separate review even in an otherwise useful source.
REVIEW = re.compile("|".join(ABSOLUTE_PATTERNS + [
    r"首创|首家|开创者|行业领先|全球领先|独家|第一名|最早|疗效|治愈|不上火|护肠胃|保护肠胃",
]))


def brief(value: str, limit: int = 76) -> str:
    text = " ".join(value.split())
    return text if len(text) <= limit else text[:limit] + "…"


def positioning_insights(
    facts: list[dict[str, Any]], evidence: list[dict[str, Any]], judgments: list[dict[str, Any]],
    position_ids: list[str], assessment: str, ai_records: list[dict[str, Any]],
    ai_ids: list[str], identity_status: str,
) -> dict[str, dict[str, Any]]:
    """Keep each conclusion tied to the particular record that supports it."""
    by_id = {fact["id"]: fact for fact in facts}
    insights = {}

    def record(key, summary, ids, basis, url=""):
        ids = list(dict.fromkeys(ids))
        judgments.append({
            "id": f"JUDGMENT-{key}", "status": "INFERRED", "statement": summary,
            "source_fact_ids": ids, "source_metric_ids": [], "basis": basis,
        })
        insights[key] = {"summary": summary, "source_ids": ids}
        if url.startswith(("https://", "http://")):
            insights[key]["source_url"] = url

    def select(key, categories, fields, missing):
        relevant = [item for item in evidence if item["category"] in categories]
        usable = [item for item in relevant if not item.get("conflicts_with")
                  and not REVIEW.search(item["claim"]) and not is_unknown(item["claim"])]
        if usable:
            item = max(usable, key=lambda row: by_id[row["fact_id"]]["status"] == "VERIFIED")
            fact_id = item["fact_id"]
            label = "核验记录" if by_id[fact_id]["status"] == "VERIFIED" else "资料显示，待核实"
            source = item.get("source_url") or item["source"]
            record(key, f"{label}｜{brief(item['claim'])}", [fact_id],
                   "按同一主体、来源及核验状态选择一项具体依据。", source)
            return True
        if relevant:
            record(key, "资料存在冲突或需专项核实，暂不作为优势。", [relevant[0]["fact_id"]],
                   "存在证据冲突或需单独证明的表述。")
            return
        for field in fields:
            fact = by_id.get(f"FACT-company-{field}")
            if fact:
                value = fact["value"]
                value = str(value[0] if isinstance(value, list) else value)
                if is_unknown(value) or REVIEW.search(value):
                    continue
                record(key, f"客户提供，待核实｜{brief(value)}", [fact["id"]],
                       "客户提供的材料仅作核对线索。")
                return True
        record(key, missing, position_ids, "当前材料中缺少可归属该主体的对应依据。")

    select("strength", STRENGTHS, ("cases", "certificates", "patents"),
           "缺少可核对的交付案例、资质或产品记录。")
    has_feature = select("differentiator", DIFFERENCES, ("differentiators",),
                         "尚未确认产品或服务有什么独特之处。")

    ids = position_ids + insights["strength"]["source_ids"] + insights["differentiator"]["source_ids"]
    negative = next(item for item in judgments if item["id"] == "JUDGMENT-negative-content")
    ids += negative["source_fact_ids"] + ai_ids
    if assessment == "CONFIRMED_NEGATIVE":
        direction = "先评估已确认负面的影响及处理结果，再评估优化空间。"
    elif assessment == "POTENTIAL_NEGATIVE":
        direction = "先核实负面线索是否涉及该企业，再评估优化空间。"
    elif identity_status == "AMBIGUOUS":
        direction = "先厘清品牌与经营主体的关系，避免把其他企业的优势写入定位。"
    elif "FACT-company-business" not in by_id and "FACT-public-positioning" not in by_id:
        direction = "先查清主营业务和服务对象，目前无法判断优化空间。"
    else:
        # Compare only the first supplied answer shown on the card, never infer overall visibility.
        answer = str(ai_records[0].get("raw_response") or "") if ai_records else ""
        anchors = []
        for field in ("brands", "products", "services"):
            fact = by_id.get(f"FACT-company-{field}")
            if fact:
                value = fact["value"]
                anchors.extend(value if isinstance(value, list) else [value])
        anchors = [str(a) for a in anchors if not is_unknown(a) and not REVIEW.search(str(a))]
        if answer and anchors:
            missing = next((a for a in anchors if a.casefold() not in answer.casefold()), None)
            if missing:
                direction = f"首条回答未直接写出「{brief(missing, 32)}」，先检查问句是否相关、是否用了别称。"
            else:
                direction = "首条回答含所列品牌或产品用语，仍需核对主体归属和业务描述。"
        elif answer:
            direction = "对照原始回答核对主营业务与服务对象，现有材料不足以判断差距。"
        elif has_feature:
            target = f"「{brief(anchors[0], 32)}」" if anchors else "该企业"
            direction = f"先核实产品特色，再测试 AI 能否将它与{target}对应。"
        elif anchors:
            direction = f"先测试 AI 能否把「{brief(anchors[0], 32)}」与该企业正确对应。"
        else:
            direction = "先核对业务定位，再用同一组问题记录 AI 如何描述客户。"
    record("geo_opportunity", direction, ids, "优先核对风险及主体，单条回答只支持原文比对。")
    return insights
