"""Conservative public-signal collector for the Standard pre-diagnostic entrypoint."""

from __future__ import annotations

import re
from html import unescape
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


MAX_PAGE_BYTES = 120_000
USER_AGENT = "GEO-BD-public-precheck/0.1"

NEGATIVE_SIGNAL_PATTERNS = {
    "penalty": ("行政处罚", "处罚决定", "经营异常", "失信被执行人", "限制高消费", "被执行人"),
    "quality": ("抽查不合格", "监督抽查不合格", "产品质量问题", "产品召回", "质量事故"),
    "complaint": ("投诉举报", "虚假宣传", "消费欺诈", "欠薪", "负面曝光"),
}

NEGATIVE_CHECK_SCOPES = {
    "penalty": "行政处罚与失信信息",
    "quality": "产品质量监督抽查",
    "complaint": "投诉与媒体负面",
}


def collect_public_inputs(
    company_name: str,
    *,
    website: str = "",
    source_urls: list[str] | None = None,
    offline: bool = True,
    timeout: float = 12.0,
    fetch: Callable[[str, float], tuple[int, str, str]] | None = None,
) -> dict[str, Any]:
    """Build diagnostic input from a name and optional public pages.

    This collector intentionally does not infer a clean negative record from an
    empty search result. Search-engine and government-portal connectors can add
    evidence later through the same ``evidence`` and ``negative_checks`` fields.
    """

    name = str(company_name or "").strip()
    if not name:
        raise ValueError("company_name is required")
    urls = _unique_urls([website, *(source_urls or [])])
    data: dict[str, Any] = {
        "company": {"name": name, "website": website or "", "negative_information": [], "observed_evidence_ids": []},
        "materials": ["公开网页采集"],
        "ai_observations": [],
        "negative_checks": [
            {"scope": "行政处罚与失信信息", "status": "not_run"},
            {"scope": "产品质量监督抽查", "status": "not_run"},
            {"scope": "投诉与媒体负面", "status": "not_run"},
        ],
        "evidence": [],
        "constraints": {
            "collector_status": "NOT_RUN" if offline else "OBSERVED",
            "identity_status": "UNKNOWN",
            "data_policy": "do not infer negative conclusions from incomplete checks",
        },
        "collection": {
            "status": "NOT_RUN" if offline else "OBSERVED",
            "requested_urls": urls,
            "fetched_urls": [],
            "errors": [],
        },
    }
    if offline or not urls:
        return data

    fetcher = fetch or _fetch_url
    for index, url in enumerate(urls, start=1):
        try:
            status_code, content_type, body = fetcher(url, timeout)
            if status_code < 200 or status_code >= 400:
                raise RuntimeError(f"HTTP {status_code}")
            title, description = _extract_page_summary(body)
            page_text = _clean_text(re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", body, flags=re.IGNORECASE | re.DOTALL))
            name_seen = name in page_text
            claim_parts = [part for part in [f"页面标题：{title}" if title else "", f"页面描述：{description}" if description else ""] if part]
            if not claim_parts:
                claim_parts = ["页面已抓取，但未提取到标题或描述；不能据此推断企业业务。"]
            data["evidence"].append(
                {
                    "id": f"C{index:03d}",
                    "claim": "；".join(claim_parts),
                    "entity": name,
                    "source": url,
                    "source_url": url,
                    "source_type": "unknown",
                    "date": None,
                    "confidence": 50,
                    "verified": False,
                    "status": "OBSERVED",
                    "category": "identity",
                    "content_type": content_type,
                }
            )
            data["company"]["observed_evidence_ids"].append(f"C{index:03d}")
            if name_seen and description and "public_positioning" not in data["company"]:
                data["company"]["public_positioning"] = {
                    "summary": description,
                    "source_url": url,
                    "evidence_id": f"C{index:03d}",
                    "status": "OBSERVED",
                }
            _append_negative_signals(data, name, url, content_type, body, index)
            data["collection"]["fetched_urls"].append(url)
        except (HTTPError, URLError, OSError, RuntimeError, ValueError) as exc:
            data["collection"]["errors"].append({"url": url, "error": str(exc)})

    if data["collection"]["fetched_urls"]:
        data["collection"]["status"] = "OBSERVED"
        data["constraints"]["identity_status"] = (
            "POSSIBLE_MATCH" if data["company"].get("public_positioning") else "UNKNOWN"
        )
    else:
        data["collection"]["status"] = "INSUFFICIENT_DATA"
        data["constraints"]["identity_status"] = "UNKNOWN"
    return data


def _fetch_url(url: str, timeout: float) -> tuple[int, str, str]:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("only http(s) URLs are supported")
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=timeout) as response:
        content_type = response.headers.get("Content-Type", "")
        body = response.read(MAX_PAGE_BYTES).decode("utf-8", errors="replace")
        return int(response.status), content_type, body


def _extract_page_summary(body: str) -> tuple[str, str]:
    title_match = re.search(r"<title[^>]*>(.*?)</title>", body, flags=re.IGNORECASE | re.DOTALL)
    description_match = re.search(
        r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']',
        body,
        flags=re.IGNORECASE | re.DOTALL,
    )
    title = _clean_text(title_match.group(1)) if title_match else ""
    description = _clean_text(description_match.group(1)) if description_match else ""
    return title[:160], description[:300]


def _append_negative_signals(
    data: dict[str, Any],
    company_name: str,
    url: str,
    content_type: str,
    body: str,
    page_index: int,
) -> None:
    """Record strong public-page signals without treating them as verified."""

    text = _clean_text(re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", body, flags=re.IGNORECASE | re.DOTALL))
    for signal_index, (category, patterns) in enumerate(NEGATIVE_SIGNAL_PATTERNS.items(), start=1):
        match = re.search("|".join(re.escape(pattern) for pattern in patterns), text, flags=re.IGNORECASE)
        if not match:
            continue
        start = max(0, match.start() - 70)
        end = min(len(text), match.end() + 110)
        snippet = text[start:end].strip()
        evidence_id = f"N{page_index:02d}{signal_index:02d}"
        data["evidence"].append(
            {
                "id": evidence_id,
                "claim": f"公开页面出现{category}负面线索“{match.group(0)}”：{snippet}",
                "entity": company_name,
                "source": url,
                "source_url": url,
                "source_type": "unknown",
                "date": None,
                "confidence": 40,
                "verified": False,
                "status": "OBSERVED",
                "category": category,
                "content_type": content_type,
                "negative_signal": True,
            }
        )
        data["company"]["observed_evidence_ids"].append(evidence_id)
        for check in data["negative_checks"]:
            if check.get("scope") == NEGATIVE_CHECK_SCOPES[category]:
                check["status"] = "potential_negative"
                check["source_urls"] = list(dict.fromkeys([*(check.get("source_urls") or []), url]))
                break


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", value))).strip()


def _unique_urls(urls: list[str]) -> list[str]:
    result: list[str] = []
    for url in urls:
        normalized = str(url or "").strip()
        if normalized and normalized not in result:
            result.append(normalized)
    return result
