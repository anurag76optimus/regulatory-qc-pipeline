import pdfplumber

def parse_pdf(file_path: str):
    pages_data = []
    with pdfplumber.open(file_path) as pdf:
        for idx, page in enumerate(pdf.pages, start=1):
            text = (page.extract_text() or "").strip()
            pages_data.append({
                "page_number": idx,
                "text": text
            })
    return pages_data