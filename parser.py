import os
from typing import Union

import pdfplumber


def extract_pdf_text(source: Union[str, os.PathLike, object]) -> str:
    """Extract text from a PDF file path or file-like object using pdfplumber."""
    pages_text = []

    if isinstance(source, (str, os.PathLike)):
        with pdfplumber.open(source) as pdf:
            for idx, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                pages_text.append(f"--- PAGE {idx} ---\n{text.strip()}")
    else:
        if hasattr(source, "seek"):
            source.seek(0)
        with pdfplumber.open(source) as pdf:
            for idx, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                pages_text.append(f"--- PAGE {idx} ---\n{text.strip()}")

    return "\n\n".join(pages_text).strip()
