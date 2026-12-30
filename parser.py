import os
from typing import Dict, List, Union

import pdfplumber


def extract_pdf_pages(source: Union[str, os.PathLike, object]) -> List[Dict[str, object]]:
    """Extract PDF text as a list of {'page': int, 'text': str} dicts."""
    pages: List[Dict[str, object]] = []

    if isinstance(source, (str, os.PathLike)):
        with pdfplumber.open(source) as pdf:
            for idx, page in enumerate(pdf.pages, start=1):
                text = (page.extract_text() or "").strip()
                pages.append({"page": idx, "text": text})
    else:
        if hasattr(source, "seek"):
            source.seek(0)
        with pdfplumber.open(source) as pdf:
            for idx, page in enumerate(pdf.pages, start=1):
                text = (page.extract_text() or "").strip()
                pages.append({"page": idx, "text": text})

    return pages


def extract_pdf_text(source: Union[str, os.PathLike, object]) -> str:
    """Compatibility helper returning joined page text."""
    pages = extract_pdf_pages(source)
    return "\n\n".join(
        f"--- PAGE {p['page']} ---\n{p['text']}" for p in pages
    ).strip()
