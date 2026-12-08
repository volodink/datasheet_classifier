from typing import Any
from io import BytesIO

import fitz
import pytesseract
from PIL import Image
from pypdf import PdfReader


class PypdfPageTextReader:
    def read_pages(self, data: bytes) -> list[str]:
        reader = PdfReader(BytesIO(data))
        return [page.extract_text() or "" for page in reader.pages]


class PyMuPdfPageRenderer:
    def render(self, data: bytes, page_number: int, dpi: int) -> Image.Image:
        document = fitz.open(stream=data, filetype="pdf")
        try:
            page = document.load_page(page_number - 1)
            matrix = fitz.Matrix(dpi / 72, dpi / 72)
            pixmap = page.get_pixmap(matrix=matrix, alpha=False)
            return Image.frombytes(
                "RGB",
                (pixmap.width, pixmap.height),
                pixmap.samples,
            )
        finally:
            document.close()


class TesseractOcrEngine:
    def recognize(self, image: Any, languages: str) -> str:
        return pytesseract.image_to_string(image, lang=languages)
