from io import BytesIO
from pypdf import PdfReader

def extract_pdf_text(data: bytes) -> tuple[str, int]:
    reader = PdfReader(BytesIO(data))
    pages = []
    for index, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        if text.strip():
            pages.append(f"--- PAGE {index} ---\n{text}")
    return "\n\n".join(pages), len(reader.pages)
