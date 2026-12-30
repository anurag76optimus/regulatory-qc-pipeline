import json
import os
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional

import pandas as pd

DB_PATH = os.getenv("QC_DB_PATH", "audit_trail.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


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
                reviewer_decision TEXT,
                reviewer_comment TEXT,
                reviewed_at TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def save_qc_report(filename: str, report: Dict[str, Any]) -> int:
    init_db()
    now = datetime.utcnow().isoformat(timespec="seconds") + "Z"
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


def update_decision(doc_id: int, decision: str, comment: str) -> None:
    init_db()
    now = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE audit_documents
            SET reviewer_decision = ?,
                reviewer_comment = ?,
                reviewed_at = ?
            WHERE id = ?
            """,
            (decision, comment, now, int(doc_id)),
        )
        conn.commit()


def get_audit_history(decision: Optional[str] = None) -> pd.DataFrame:
    init_db()
    query = """
        SELECT
            id AS "ID",
            filename AS "Filename",
            overall_status AS "QC Status",
            total_rules AS "Total Rules",
            passed AS "Passed",
            failed AS "Failed",
            reviewer_decision AS "Reviewer Decision",
            reviewer_comment AS "Reviewer Comment",
            reviewed_at AS "Reviewed At",
            created_at AS "Created At"
        FROM audit_documents
    """
    params: List[Any] = []
    if decision and decision != "All":
        query += " WHERE reviewer_decision = ?"
        params.append(decision)
    query += " ORDER BY id DESC"

    with get_connection() as conn:
        df = pd.read_sql_query(query, conn, params=params)
    return df
