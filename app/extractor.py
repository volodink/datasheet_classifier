from io import BytesIO

import fitz
import pytesseract
from PIL import Image
from pypdf import PdfReader


def extract_pdf_text(
    data: bytes,
    ocr_languages: str = "rus+eng",
    ocr_dpi: int = 200,
) -> tuple[str, int, list[int]]:
    """Extract native PDF text and OCR pages that contain only images."""
    reader = PdfReader(BytesIO(data))
    document = fitz.open(stream=data, filetype="pdf")
    pages: list[str] = []
    ocr_pages: list[int] = []

    for index, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        if text.strip():
            pages.append(f"--- PAGE {index} ---\n{text}")
            continue

        pdf_page = document.load_page(index - 1)
        matrix = fitz.Matrix(ocr_dpi / 72, ocr_dpi / 72)
        pixmap = pdf_page.get_pixmap(matrix=matrix, alpha=False)
        image = Image.frombytes("RGB", [pixmap.width, pixmap.height], pixmap.samples)
        ocr_text = pytesseract.image_to_string(image, lang=ocr_languages)
        if ocr_text.strip():
            pages.append(f"--- PAGE {index} OCR ---\n{ocr_text}")
            ocr_pages.append(index)

    document.close()
    return "\n\n".join(pages), len(reader.pages), ocr_pages
