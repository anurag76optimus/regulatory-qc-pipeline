import sqlite3
import json
from datetime import datetime

DB_PATH = "qc_audit.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT,
            overall_status TEXT,
            report_json TEXT,
            reviewer_decision TEXT DEFAULT 'PENDING',
            reviewer_comment TEXT DEFAULT '',
            created_at TEXT
        )
    """)
    conn.commit()
    conn.close()

def save_report(filename: str, report: dict) -> int:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO documents (filename, overall_status, report_json, created_at)
        VALUES (?, ?, ?, ?)
    """, (filename, report["overall_status"], json.dumps(report), datetime.utcnow().isoformat()))
    doc_id = cur.lastrowid
    conn.commit()
    conn.close()
    return doc_id

def update_decision(doc_id: int, decision: str, comment: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        UPDATE documents SET reviewer_decision = ?, reviewer_comment = ?
        WHERE id = ?
    """, (decision, comment, doc_id))
    conn.commit()
    conn.close()

def get_all_documents():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    rows = cur.execute("SELECT * FROM documents ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]