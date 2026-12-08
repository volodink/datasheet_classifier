from ..models import ExtractedDocument, ExtractedPage
from ..ports import OcrEngine, PageRenderer, PageTextReader


class PdfDocumentExtractor:
    def __init__(
        self,
        text_reader: PageTextReader,
        renderer: PageRenderer,
        ocr_engine: OcrEngine,
        ocr_languages: str,
        ocr_dpi: int,
    ):
        self._text_reader = text_reader
        self._renderer = renderer
        self._ocr_engine = ocr_engine
        self._ocr_languages = ocr_languages
        self._ocr_dpi = ocr_dpi

    def extract(self, data: bytes) -> ExtractedDocument:
        native_pages = self._text_reader.read_pages(data)
        sections: list[str] = []
        pages: list[ExtractedPage] = []
        ocr_pages: list[int] = []

        for page_number, native_text in enumerate(native_pages, start=1):
            if native_text.strip():
                sections.append(f"--- PAGE {page_number} ---\n{native_text}")
                pages.append(ExtractedPage(page_number, native_text))
                continue

            image = self._renderer.render(data, page_number, self._ocr_dpi)
            ocr_text = self._ocr_engine.recognize(image, self._ocr_languages)
            if ocr_text.strip():
                sections.append(f"--- PAGE {page_number} OCR ---\n{ocr_text}")
                ocr_pages.append(page_number)
                pages.append(ExtractedPage(page_number, ocr_text, via_ocr=True))

        return ExtractedDocument(
            text="\n\n".join(sections),
            page_count=len(native_pages),
            ocr_pages=tuple(ocr_pages),
            pages=tuple(pages),
        )
