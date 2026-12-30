import re
from datetime import datetime

REQUIRED_SECTIONS = [
    ("QC-01", "Purpose", r"\bpurpose\b|\bobjective\b"),
    ("QC-02", "Scope", r"\bscope\b"),
    ("QC-03", "Responsibilities", r"\bresponsibilit(y|ies)\b"),
    ("QC-04", "Procedure", r"\bprocedure\b"),
    ("QC-05", "References", r"\breferences?\b"),
    ("QC-06", "Revision History", r"\brevision history\b"),
]

FORBIDDEN_TERMS = ["TBD", "DRAFT", "LOREM IPSUM", "INSERT HERE", "XXX"]

def _find_snippet(pages, pattern):
    regex = re.compile(pattern, re.IGNORECASE)
    for p in pages:
        match = regex.search(p["text"])
        if match:
            start = max(0, match.start() - 30)
            end = min(len(p["text"]), match.end() + 70)
            return p["page_number"], p["text"][start:end].replace("\n", " ")
    return None, None

def run_qc_checks(pages):
    results = []

    for rule_id, name, pattern in REQUIRED_SECTIONS:
        page_num, snippet = _find_snippet(pages, pattern)
        results.append({
            "rule_id": rule_id,
            "rule_name": f"Mandatory Section: {name}",
            "status": "PASS" if page_num else "FAIL",
            "page_number": page_num or "-",
            "evidence_quote": snippet or "Section not found.",
            "reason": f"'{name}' section present." if page_num else f"Missing '{name}' section."
        })

    # SOP ID Check
    page_num, snippet = _find_snippet(pages, r"\bSOP[-_ ]?[A-Z0-9]{2,10}([-_ ]?\d{1,5})?\b")
    results.append({
        "rule_id": "QC-07",
        "rule_name": "SOP Identifier Format",
        "status": "PASS" if page_num else "FAIL",
        "page_number": page_num or "-",
        "evidence_quote": snippet or "No SOP ID found.",
        "reason": "Valid SOP ID detected." if page_num else "Missing standard SOP ID (e.g., SOP-QA-001)."
    })

    # Version Check
    page_num, snippet = _find_snippet(pages, r"\b(version|ver\.?)\s*[:#]?\s*\d+(\.\d+)?\b")
    results.append({
        "rule_id": "QC-08",
        "rule_name": "Document Version Control",
        "status": "PASS" if page_num else "FAIL",
        "page_number": page_num or "-",
        "evidence_quote": snippet or "No version found.",
        "reason": "Version present." if page_num else "Missing version number."
    })

    # Signature / Approval Block Check
    page_num, snippet = _find_snippet(pages, r"\b(approved by|authorized signatory|signature|reviewed by)\b")
    results.append({
        "rule_id": "QC-09",
        "rule_name": "Approval / Signature Block",
        "status": "PASS" if page_num else "FAIL",
        "page_number": page_num or "-",
        "evidence_quote": snippet or "No signature block found.",
        "reason": "Approval block present." if page_num else "Missing signature/approval block."
    })

    # Forbidden Terms Check
    found_bad = []
    bad_page = None
    for term in FORBIDDEN_TERMS:
        p_num, _ = _find_snippet(pages, rf"\b{re.escape(term)}\b")
        if p_num:
            found_bad.append(term)
            bad_page = bad_page or p_num

    results.append({
        "rule_id": "QC-10",
        "rule_name": "No Draft / Placeholder Text",
        "status": "FAIL" if found_bad else "PASS",
        "page_number": bad_page or "-",
        "evidence_quote": f"Found: {', '.join(found_bad)}" if found_bad else "Clean text.",
        "reason": "Contains draft/placeholder text." if found_bad else "No forbidden terms."
    })

    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")

    return {
        "checked_at": datetime.utcnow().isoformat() + "Z",
        "total_rules": len(results),
        "passed": passed,
        "failed": failed,
        "overall_status": "APPROVED_READY" if failed == 0 else "REJECTED_FIX_REQUIRED",
        "results": results,
    }