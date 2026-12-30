import re
from typing import Any, Dict, List, Union

REQUIRED_SECTIONS = [
    ("QC-01", "Document Control / SOP ID", r"\b(sop[-_\s]?\d+|doc[-_\s]?id|document\s+control)\b"),
    ("QC-02", "Effective Date", r"\b(effective\s+date|date\s+of\s+issue)\b"),
    ("QC-03", "Version / Revision Number", r"\b(version|rev(?:ision)?\s*[:#]?\s*\d+|v\d+(\.\d+)?)\b"),
    ("QC-04", "Scope & Applicability", r"\b(scope|applicability)\b"),
    ("QC-05", "Roles & Responsibilities", r"\b(responsibilit(?:y|ies)|roles?)\b"),
    ("QC-06", "Definitions / Acronyms", r"\b(definitions?|abbreviations?|acronyms?)\b"),
    ("QC-07", "Procedure / Workflow", r"\b(procedure|workflow|methodology|steps?)\b"),
    ("QC-08", "Acceptance Criteria / Limits", r"\b(acceptance\s+criteria|specification|limits?|thresholds?)\b"),
    ("QC-09", "References / Regulatory Basis", r"\b(references?|ich|fda|ema|cdscco|21\s*cfr|gmp)\b"),
    ("QC-10", "Approval / Sign-Off", r"\b(approv(?:ed|al)|sign(?:ed|\s*off)|author(?:ized)?\s+by)\b"),
]


def _normalize_pages(pages: Any) -> List[Dict[str, Union[int, str]]]:
    if isinstance(pages, str):
        return [{"page": 1, "text": pages}]
    if isinstance(pages, list):
        normalized: List[Dict[str, Union[int, str]]] = []
        for idx, p in enumerate(pages, start=1):
            if isinstance(p, dict):
                normalized.append(
                    {
                        "page": p.get("page", idx),
                        "text": str(p.get("text", "")),
                    }
                )
            else:
                normalized.append({"page": idx, "text": str(p)})
        return normalized
    return [{"page": 1, "text": str(pages or "")}]


def _find_snippet(pages: List[Dict[str, Union[int, str]]], pattern: str):
    regex = re.compile(pattern, re.IGNORECASE)
    for p in pages:
        text = str(p.get("text", ""))
        match = regex.search(text)
        if match:
            start = max(0, match.start() - 30)
            end = min(len(text), match.end() + 70)
            snippet = " ".join(text[start:end].split())
            return p.get("page", 1), snippet
    return None, "Not found in document"


def run_qc_checks(pages: Any) -> Dict[str, Any]:
    normalized_pages = _normalize_pages(pages)
    results = []

    for rule_id, name, pattern in REQUIRED_SECTIONS:
        page_num, snippet = _find_snippet(normalized_pages, pattern)
        found = page_num is not None
        results.append(
            {
                "Rule ID": rule_id,
                "Rule": f"Mandatory Section: {name}",
                "Status": "PASS" if found else "FAIL",
                "Page": page_num if found else "-",
                "Evidence": snippet,
            }
        )

    total_rules = len(results)
    passed = sum(1 for r in results if r["Status"] == "PASS")
    failed = total_rules - passed

    if failed == 0:
        overall_status = "PASS"
    elif passed >= 7:
        overall_status = "REVIEW_REQUIRED"
    else:
        overall_status = "FAIL"

    return {
        "total_rules": total_rules,
        "passed": passed,
        "failed": failed,
        "overall_status": overall_status,
        "results": results,
    }
