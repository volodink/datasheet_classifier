from ..errors import (
    DocumentExtractionError,
    EmptyDocumentError,
    FileTooLargeError,
)
from ..models import ExtractedDocument
from ..ports import DatasheetAnalyzer, DocumentExtractor
from ..schemas import DatasheetResult
from .regex_enrichment import enrich


class DatasheetParsingService:
    def __init__(
        self,
        extractor: DocumentExtractor,
        analyzer: DatasheetAnalyzer,
        max_file_size_bytes: int,
    ):
        self._extractor = extractor
        self._analyzer = analyzer
        self._max_file_size_bytes = max_file_size_bytes

    async def parse(self, data: bytes) -> DatasheetResult:
        if len(data) > self._max_file_size_bytes:
            raise FileTooLargeError("Файл слишком большой")

        try:
            extraction = self._extractor.extract(data)
        except Exception as exc:
            raise DocumentExtractionError(
                "Не удалось прочитать PDF или выполнить OCR"
            ) from exc

        if not extraction.text.strip():
            raise EmptyDocumentError(
                "Не удалось извлечь текст из PDF даже через OCR"
            )

        result = await self._analyzer.analyze(extraction.text)
        result = enrich(result, extraction.pages)
        self._add_provenance(result, extraction)
        return result

    @staticmethod
    def _add_provenance(
        result: DatasheetResult,
        extraction: ExtractedDocument,
    ) -> None:
        result.source_pages = sorted(
            set(result.source_pages) | set(extraction.ocr_pages)
        )
        if not result.source_pages:
            result.source_pages = list(range(1, extraction.page_count + 1))

        if extraction.ocr_pages:
            pages = ", ".join(map(str, extraction.ocr_pages))
            result.warnings.append(f"Для страниц выполнено OCR: {pages}")
