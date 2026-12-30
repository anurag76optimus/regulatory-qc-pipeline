import hashlib
import json
import os
import tempfile

import pandas as pd
import streamlit as st

from database import (
    get_audit_history,
    get_audit_trail_export,
    get_decision_history,
    get_hash_matches,
    save_qc_report,
    update_decision,
)
from parser import extract_pdf_pages, extract_pdf_text
from qc_engine import run_qc_checks

st.set_page_config(
    page_title="Automated Regulatory Document QC Pipeline",
    page_icon="📋",
    layout="wide",
)

st.markdown(
    """
    <style>
        .block-container {
            padding-top: 1.75rem;
            padding-bottom: 2.5rem;
            max-width: 1200px;
        }
        .qc-header {
            background: linear-gradient(135deg, #0F172A 0%, #0F766E 100%);
            color: #FFFFFF;
            padding: 1.5rem 1.75rem;
            border-radius: 14px;
            margin-bottom: 1.25rem;
            box-shadow: 0 8px 24px rgba(15, 23, 42, 0.08);
        }
        .qc-badge {
            display: inline-block;
            background: rgba(255, 255, 255, 0.16);
            border: 1px solid rgba(255, 255, 255, 0.25);
            color: #F0FDFA;
            font-size: 0.78rem;
            font-weight: 600;
            padding: 0.25rem 0.65rem;
            border-radius: 999px;
            margin-bottom: 0.65rem;
        }
        .qc-header h1 {
            margin: 0;
            font-size: 1.75rem;
            font-weight: 700;
            color: #FFFFFF;
            letter-spacing: -0.02em;
        }
        .qc-header p {
            margin: 0.4rem 0 0;
            color: #E2E8F0;
            font-size: 0.96rem;
        }
        div[data-testid="stMetric"] {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 0.9rem 1.1rem;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        }
        div[data-testid="stMetricLabel"] {
            color: #475569;
            font-weight: 600;
        }
        div[data-testid="stMetricValue"] {
            color: #0F172A;
            font-weight: 700;
        }
        .stButton > button {
            border-radius: 8px;
            font-weight: 600;
        }
    </style>
    <div class="qc-header">
        <div class="qc-badge">QC-01 to QC-10 • Deterministic Audit Trail</div>
        <h1>Automated Regulatory Document QC Pipeline</h1>
        <p>SOP document compliance checks, SHA-256 integrity flags, decision history, and CSV exports</p>
    </div>
    """,
    unsafe_allow_html=True,
)


def _compute_sha256(file_bytes: bytes) -> str:
    return hashlib.sha256(file_bytes).hexdigest()


def _normalize_history_df(raw_history) -> pd.DataFrame:
    if raw_history is None:
        return pd.DataFrame()
    if isinstance(raw_history, pd.Series):
        return raw_history.to_frame().T if not raw_history.empty else pd.DataFrame()
    df = raw_history if isinstance(raw_history, pd.DataFrame) else pd.DataFrame(raw_history)
    if df.empty:
        return df
    df = df.loc[:, ~df.columns.duplicated()].copy()
    drop_cols = [c for c in df.columns if str(c).startswith("Unnamed")]
    if drop_cols:
        df = df.drop(columns=drop_cols)
    return df.reset_index(drop=True)


def _safe_scalar_text(df: pd.DataFrame, col: str, default: str = "") -> str:
    if df is None or df.empty or col not in df.columns:
        return default
    col_data = df[col]
    if isinstance(col_data, pd.DataFrame):
        col_data = col_data.iloc[:, 0]
    if col_data.empty:
        return default
    val = col_data.iloc[0]
    if isinstance(val, pd.Series):
        non_null = val.dropna()
        val = non_null.iloc[0] if not non_null.empty else default
    try:
        if pd.isna(val):
            return default
    except Exception:
        pass
    return str(val)


def _style_status(val):
    if isinstance(val, (pd.Series, pd.DataFrame)):
        return ""
    text = str(val).strip().upper()
    if "FAIL" in text or "REJECT" in text or "MODIFIED" in text:
        return "background-color: #FEE2E2; color: #991B1B; font-weight: 700;"
    if (
        "REVIEW" in text
        or "REVISION" in text
        or "WARN" in text
        or "DUPLICATE" in text
        or "REUPLOAD" in text
    ):
        return "background-color: #FEF3C7; color: #92400E; font-weight: 700;"
    if "PASS" in text or "APPROV" in text or "NEW" in text:
        return "background-color: #DCFCE7; color: #166534; font-weight: 700;"
    return ""


def _safe_style_dataframe(df: pd.DataFrame, target_cols):
    if df is None or df.empty:
        return df
    clean_df = df.loc[:, ~df.columns.duplicated()].reset_index(drop=True)
    styler = clean_df.style
    applied = False
    for col in target_cols:
        if col in clean_df.columns:
            styler = styler.map(_style_status, subset=[col])
            applied = True
    return styler if applied else clean_df


def _parse_uploaded_pages(uploaded_file):
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(uploaded_file.getbuffer())
            tmp_path = tmp.name
        return extract_pdf_pages(tmp_path)
    except Exception:
        text = extract_pdf_text(uploaded_file)
        return [{"page": 1, "text": text}]
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)


upload_col, action_col = st.columns([3, 1])
uploaded_file = upload_col.file_uploader("Upload Regulatory PDF (SOP)", type=["pdf"])
run_clicked = action_col.button(
    "Run QC Checks",
    type="primary",
    use_container_width=True,
    disabled=(uploaded_file is None),
)

if uploaded_file is not None and run_clicked:
    with st.spinner("Computing SHA-256 and running QC-01 to QC-10 checks..."):
        raw_bytes = bytes(uploaded_file.getbuffer())
        file_sha256 = _compute_sha256(raw_bytes)
        pages = _parse_uploaded_pages(uploaded_file)
        report = run_qc_checks(pages)

        if isinstance(report, str):
            report = json.loads(report)

        if isinstance(report, list):
            report = {
                "results": report,
                "total_rules": len(report),
                "passed": sum(
                    1
                    for r in report
                    if str(r.get("Status", r.get("status", ""))).upper() == "PASS"
                ),
                "failed": sum(
                    1
                    for r in report
                    if str(r.get("Status", r.get("status", ""))).upper() == "FAIL"
                ),
                "overall_status": "COMPLETED",
            }

        doc_id = report.get("doc_id")
        if doc_id is None:
            doc_id = save_qc_report(uploaded_file.name, report, file_sha256=file_sha256)

    st.session_state["latest_report"] = report
    st.session_state["latest_filename"] = uploaded_file.name
    st.session_state["latest_doc_id"] = doc_id
    st.session_state["latest_sha256"] = file_sha256

if "latest_report" in st.session_state:
    report = st.session_state["latest_report"]
    if isinstance(report, str):
        report = json.loads(report)
    doc_id = st.session_state["latest_doc_id"]
    latest_filename = str(st.session_state.get("latest_filename", ""))
    latest_sha256 = str(st.session_state.get("latest_sha256", ""))
    results_df = _normalize_history_df(report.get("results", []))

    matches_df = _normalize_history_df(
        get_hash_matches(latest_filename, latest_sha256, exclude_doc_id=doc_id)
    )
    current_history_df = _normalize_history_df(get_audit_history())
    integrity_status = "NEW"
    if not current_history_df.empty and "ID" in current_history_df.columns:
        current_row = current_history_df[
            current_history_df["ID"].astype(str) == str(doc_id)
        ]
        integrity_status = _safe_scalar_text(current_row, "Integrity Status", "NEW")

    if integrity_status == "MODIFIED_CONTENT":
        st.warning(
            f"Modified content detected for `{latest_filename}`: SHA-256 differs from previous uploads with this filename."
        )
    elif integrity_status == "DUPLICATE_EXACT":
        st.info(
            f"Exact duplicate detected: `{latest_filename}` matches a previously audited SHA-256 hash."
        )
    elif integrity_status == "REUPLOAD_SAME_HASH":
        st.info(
            "Same content under a new filename: SHA-256 matches an earlier upload."
        )

    if latest_sha256:
        st.caption(f"SHA-256: `{latest_sha256}` • Integrity Flag: `{integrity_status}`")

    if not matches_df.empty:
        with st.expander(f"Prior Hash / Filename Matches ({len(matches_df)})", expanded=False):
            st.dataframe(
                _safe_style_dataframe(matches_df, ["Integrity Status", "Latest Decision"]),
                use_container_width=True,
                hide_index=True,
            )

    total_rules = int(report.get("total_rules", len(results_df)))
    passed_count = int(
        report.get(
            "passed",
            int((results_df["Status"].astype(str).str.upper() == "PASS").sum())
            if not results_df.empty and "Status" in results_df.columns
            else 0,
        )
    )
    failed_count = int(
        report.get(
            "failed",
            int((results_df["Status"].astype(str).str.upper() == "FAIL").sum())
            if not results_df.empty and "Status" in results_df.columns
            else 0,
        )
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Rules", total_rules)
    m2.metric("Passed", passed_count)
    m3.metric("Failed", failed_count)
    m4.metric("Overall Status", str(report.get("overall_status", "COMPLETED")))

    st.subheader("QC Rule Findings")
    if not results_df.empty:
        st.dataframe(
            _safe_style_dataframe(results_df, ["Status"]),
            use_container_width=True,
            hide_index=True,
        )
        st.download_button(
            "Download QC Report (CSV)",
            data=results_df.to_csv(index=False).encode("utf-8"),
            file_name=f"qc_report_doc_{doc_id}.csv",
            mime="text/csv",
        )
    else:
        st.info("No rule findings returned for this document.")

    st.subheader("Reviewer Decision (Audit Log)")
    r_col, d_col, c_col = st.columns([1.1, 1, 2.2])
    reviewer_name = r_col.text_input(
        "Reviewer Name",
        placeholder="e.g. A. Kulkarni",
        key=f"reviewer_{doc_id}",
    )
    decision = d_col.selectbox(
        "Decision",
        ["APPROVED", "NEEDS_REVISION", "REJECTED"],
        key=f"decision_{doc_id}",
    )
    comment = c_col.text_input(
        "Mandatory Reviewer Comment",
        placeholder="Enter audit note or required revision details...",
        key=f"comment_{doc_id}",
    )
    if st.button("Submit Decision", type="primary"):
        reviewer_clean = str(reviewer_name or "").strip()
        comment_clean = str(comment or "").strip()
        if not reviewer_clean:
            st.error("Reviewer name is mandatory before saving.")
        elif not comment_clean:
            st.error("Reviewer comment is mandatory before saving.")
        else:
            update_decision(
                doc_id,
                decision,
                comment_clean,
                reviewer_name=reviewer_clean,
            )
            st.success(
                f"Audit log updated for Document #{doc_id}: {decision} by {reviewer_clean}"
            )
            st.rerun()

    doc_decisions_df = _normalize_history_df(get_decision_history(doc_id=doc_id))
    with st.expander(
        f"Decision History for Document #{doc_id}",
        expanded=not doc_decisions_df.empty,
    ):
        if not doc_decisions_df.empty:
            st.dataframe(
                _safe_style_dataframe(doc_decisions_df, ["Decision"]),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No decisions recorded for this document yet.")

st.divider()
st.subheader("Audit History")

history_df = _normalize_history_df(get_audit_history())
trail_export_df = _normalize_history_df(get_audit_trail_export())

if not history_df.empty:
    decision_col = next(
        (
            c
            for c in history_df.columns
            if "decision" in str(c).lower() and "count" not in str(c).lower()
        ),
        None,
    )

    f1, f2, f3 = st.columns([1.2, 1.2, 1.2])
    if decision_col:
        options = ["All"] + sorted(
            history_df[decision_col].dropna().astype(str).unique().tolist()
        )
        selected_decision = f1.selectbox("Filter by Decision", options)
        filtered_df = (
            history_df
            if selected_decision == "All"
            else history_df[history_df[decision_col].astype(str) == selected_decision]
        )
    else:
        filtered_df = history_df

    search_term = str(
        f2.text_input(
            "Search Filename / Hash / Reviewer",
            placeholder="e.g. sop_review.pdf or MODIFIED_CONTENT",
        )
        or ""
    ).strip()
    if search_term:
        mask = filtered_df.apply(
            lambda row: search_term.lower() in " ".join(row.astype(str)).lower(),
            axis=1,
        )
        filtered_df = filtered_df[mask]

    f3.metric("Matching Records", len(filtered_df))

    st.dataframe(
        _safe_style_dataframe(
            filtered_df,
            ["QC Status", "Integrity Status", "Reviewer Decision"],
        ),
        use_container_width=True,
        hide_index=True,
    )

    exp1, exp2 = st.columns(2)
    exp1.download_button(
        "Download Audit History (CSV)",
        data=filtered_df.to_csv(index=False).encode("utf-8"),
        file_name="audit_history.csv",
        mime="text/csv",
        use_container_width=True,
    )
    exp2.download_button(
        "Download Full Audit Trail CSV (With SHA-256)",
        data=trail_export_df.to_csv(index=False).encode("utf-8"),
        file_name="audit_trail_full.csv",
        mime="text/csv",
        use_container_width=True,
    )

    all_decisions_df = _normalize_history_df(get_decision_history())
    with st.expander("Full Chronological Decision Log (All Documents)"):
        if not all_decisions_df.empty:
            st.dataframe(
                _safe_style_dataframe(all_decisions_df, ["Decision"]),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No reviewer sign-offs recorded yet.")
else:
    st.info("No audit records found yet.")
