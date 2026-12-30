import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd

DB_PATH = os.getenv("QC_DB_PATH", "audit_trail.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                overall_status TEXT NOT NULL,
                total_rules INTEGER NOT NULL DEFAULT 10,
                passed INTEGER NOT NULL DEFAULT 0,
                failed INTEGER NOT NULL DEFAULT 0,
                report_json TEXT,
                reviewer_name TEXT,
                reviewer_decision TEXT,
                reviewer_comment TEXT,
                reviewed_at TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_decisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL,
                reviewer_name TEXT NOT NULL,
                decision TEXT NOT NULL,
                comment TEXT NOT NULL,
                decided_at TEXT NOT NULL,
                FOREIGN KEY (document_id) REFERENCES audit_documents (id)
            )
            """
        )

        existing_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(audit_documents)").fetchall()
        }
        if "reviewer_name" not in existing_cols:
            conn.execute("ALTER TABLE audit_documents ADD COLUMN reviewer_name TEXT")

        conn.commit()


def save_qc_report(filename: str, report: Dict[str, Any]) -> int:
    init_db()
    now = _utc_now_iso()
    total_rules = int(report.get("total_rules", len(report.get("results", []))))
    passed = int(report.get("passed", 0))
    failed = int(report.get("failed", 0))
    overall_status = str(report.get("overall_status", "COMPLETED"))
    report_json = json.dumps(report, ensure_ascii=False)

    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO audit_documents (
                filename, overall_status, total_rules, passed, failed,
                report_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (filename, overall_status, total_rules, passed, failed, report_json, now),
        )
        conn.commit()
        return int(cursor.lastrowid)


def update_decision(
    doc_id: int,
    decision: str,
    comment: str,
    reviewer_name: str = "Anonymous Reviewer",
) -> None:
    init_db()
    now = _utc_now_iso()
    clean_reviewer = reviewer_name.strip() or "Anonymous Reviewer"
    clean_decision = decision.strip()
    clean_comment = comment.strip()

    with get_connection() as conn:
        conn.execute(
            """
            UPDATE audit_documents
            SET reviewer_name = ?,
                reviewer_decision = ?,
                reviewer_comment = ?,
                reviewed_at = ?
            WHERE id = ?
            """,
            (clean_reviewer, clean_decision, clean_comment, now, int(doc_id)),
        )
        conn.execute(
            """
            INSERT INTO audit_decisions (
                document_id, reviewer_name, decision, comment, decided_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (int(doc_id), clean_reviewer, clean_decision, clean_comment, now),
        )
        conn.commit()


def get_audit_history(decision: Optional[str] = None) -> pd.DataFrame:
    init_db()
    query = """
        SELECT
            d.id AS "ID",
            d.filename AS "Filename",
            d.overall_status AS "QC Status",
            d.total_rules AS "Total Rules",
            d.passed AS "Passed",
            d.failed AS "Failed",
            d.reviewer_name AS "Reviewer Name",
            d.reviewer_decision AS "Reviewer Decision",
            d.reviewer_comment AS "Reviewer Comment",
            d.reviewed_at AS "Reviewed At",
            COUNT(h.id) AS "Decision Count",
            d.created_at AS "Created At"
        FROM audit_documents d
        LEFT JOIN audit_decisions h ON h.document_id = d.id
    """
    params: List[Any] = []
    if decision and decision != "All":
        query += " WHERE d.reviewer_decision = ?"
        params.append(decision)
    query += " GROUP BY d.id ORDER BY d.id DESC"

    with get_connection() as conn:
        return pd.read_sql_query(query, conn, params=params)


def get_decision_history(doc_id: Optional[int] = None) -> pd.DataFrame:
    init_db()
    base_query = """
        SELECT
            h.id AS "Decision ID",
            h.document_id AS "Document ID",
            d.filename AS "Filename",
            h.reviewer_name AS "Reviewer Name",
            h.decision AS "Decision",
            h.comment AS "Comment",
            h.decided_at AS "Decided At"
        FROM audit_decisions h
        LEFT JOIN audit_documents d ON d.id = h.document_id
    """
    params: List[Any] = []
    if doc_id is not None:
        base_query += " WHERE h.document_id = ?"
        params.append(int(doc_id))
    base_query += " ORDER BY h.id DESC"

    with get_connection() as conn:
        return pd.read_sql_query(base_query, conn, params=params)


def get_audit_trail_export() -> pd.DataFrame:
    init_db()
    query = """
        SELECT
            d.id AS "Document ID",
            d.filename AS "Filename",
            d.overall_status AS "QC Status",
            d.total_rules AS "Total Rules",
            d.passed AS "Passed",
            d.failed AS "Failed",
            d.created_at AS "Document Created At",
            h.id AS "Decision ID",
            COALESCE(h.reviewer_name, d.reviewer_name) AS "Reviewer Name",
            COALESCE(h.decision, d.reviewer_decision) AS "Decision",
            COALESCE(h.comment, d.reviewer_comment) AS "Reviewer Comment",
            COALESCE(h.decided_at, d.reviewed_at) AS "Decided At"
        FROM audit_documents d
        LEFT JOIN audit_decisions h ON h.document_id = d.id
        ORDER BY d.id DESC, h.id DESC
    """
    with get_connection() as conn:
        return pd.read_sql_query(query, conn)
