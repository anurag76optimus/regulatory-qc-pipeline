# Automated Regulatory Document QC Pipeline

A deterministic quality-control (QC) and audit-trail application for Standard Operating Procedure (SOP) PDFs. Built with Streamlit, `pdfplumber`, a `QC-01` to `QC-10` regex rule engine, SHA-256 file integrity classification, and SQLite persistence.

## Key Capabilities
- **Page-Normalized PDF Extraction (`parser.py`)**: Extracts text per page using `pdfplumber` with page-structure normalization to avoid indexing and `Series` truth-value errors.
- **Deterministic Rule Engine (`qc_engine.py`)**: Evaluates `QC-01` through `QC-10` against normalized page payloads and surfaces rule status, match snippets, and summary counts.
- **SHA-256 Integrity & Deduplication (`database.py`, `app.py`)**: Computes a SHA-256 digest for every uploaded PDF and classifies files as `NEW`, `DUPLICATE_EXACT`, `REUPLOAD_SAME_HASH`, or `MODIFIED_CONTENT`.
- **Immutable Reviewer Audit Trail**: Enforces mandatory reviewer name, decision, and comment fields, updates the latest document summary in `audit_documents`, and appends every sign-off to `audit_decisions`.
- **Search, Filtering & CSV Exports**: Supports decision filtering, full-text search across filenames/hashes/reviewers, per-document QC report CSV downloads, and flattened audit-trail exports (`audit_trail_full.csv`).

## Architecture
```text
Uploaded PDF ─▶ SHA-256 Digest (app.py) ─▶ parser.py (pdfplumber) ─▶ Normalized Pages
                                                                             │
                                                                             ▼
                                                              qc_engine.py (QC-01..QC-10)
                                                                             │
                                                                             ▼
                                                           database.py (SQLite: audit_trail.db)
                                                             ├── audit_documents (metadata, SHA-256, integrity_status, QC summary, latest review)
                                                             └── audit_decisions (append-only reviewer decision history)
