import os
import json
import tempfile
import pandas as pd
import streamlit as st
from parser import parse_pdf
from qc_engine import run_qc_checks
from database import init_db, save_report, update_decision, get_all_documents

init_db()
st.set_page_config(page_title="Regulatory Doc QC Pipeline", layout="wide")

st.title("Automated Regulatory Document QC Pipeline")
st.caption("Pharma SOP Quality Control • Deterministic Checks + Audit Trail")

uploaded_file = st.file_uploader("Upload Regulatory PDF (SOP)", type=["pdf"])

if uploaded_file is not None and st.button("Run QC Checks", type="primary"):
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(uploaded_file.read())
        tmp_path = tmp.name

    try:
        pages = parse_pdf(tmp_path)
        report = run_qc_checks(pages)
        doc_id = save_report(uploaded_file.name, report)
        st.session_state["last_doc_id"] = doc_id
        st.session_state["last_report"] = report
        st.success(f"QC completed! Saved as Document ID #{doc_id}")
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

if "last_report" in st.session_state:
    report = st.session_state["last_report"]
    doc_id = st.session_state["last_doc_id"]

    c1, c2, c3 = st.columns(3)
    c1.metric("Total Rules", report["total_rules"])
    c2.metric("Passed", report["passed"])
    c3.metric("Failed", report["failed"])

    df = pd.DataFrame(report["results"])
    st.subheader("QC Rule Findings")
    st.dataframe(df, use_container_width=True)

    st.download_button(
        "Download QC Report (CSV)",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name=f"qc_report_doc_{doc_id}.csv",
        mime="text/csv",
    )

    st.subheader("Reviewer Decision (Audit Log)")
    col1, col2 = st.columns([1, 2])
    decision = col1.selectbox("Decision", ["APPROVED", "REJECTED", "NEEDS_REVISION"])
    comment = col2.text_input("Mandatory Reviewer Comment")
    if st.button("Submit Decision"):
        if not comment.strip():
            st.error("Comment likhna zaroori hai.")
        else:
            update_decision(doc_id, decision, comment.strip())
            st.success(f"Audit log updated: {decision}")

st.divider()
st.subheader("Audit History")
docs = get_all_documents()
if docs:
    summary_df = pd.DataFrame([{
        "ID": d["id"],
        "Filename": d["filename"],
        "QC Status": d["overall_status"],
        "Reviewer Decision": d["reviewer_decision"],
        "Comment": d["reviewer_comment"],
        "Timestamp": d["created_at"],
    } for d in docs])
    st.dataframe(summary_df, use_container_width=True)
else:
    st.info("Abhi tak koi document check nahi hua hai.")