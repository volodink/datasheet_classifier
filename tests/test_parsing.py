import asyncio

import pytest

from app.errors import FileTooLargeError
from app.models import ExtractedDocument
from app.schemas import DatasheetResult
from app.services.parsing import DatasheetParsingService


class FakeExtractor:
    def extract(self, data: bytes) -> ExtractedDocument:
        return ExtractedDocument(
            text="part number: AD8665",
            page_count=1,
            ocr_pages=(1,),
        )


class FakeAnalyzer:
    async def analyze(self, text: str) -> DatasheetResult:
        return DatasheetResult(part_number="AD8665", confidence=0.9)


def test_service_adds_ocr_provenance() -> None:
    service = DatasheetParsingService(
        extractor=FakeExtractor(),
        analyzer=FakeAnalyzer(),
        max_file_size_bytes=100,
    )

    result = asyncio.run(service.parse(b"pdf"))

    assert result.part_number == "AD8665"
    assert result.source_pages == [1]
    assert result.warnings == ["Для страниц выполнено OCR: 1"]


def test_service_rejects_large_file() -> None:
    service = DatasheetParsingService(
        extractor=FakeExtractor(),
        analyzer=FakeAnalyzer(),
        max_file_size_bytes=2,
    )

    with pytest.raises(FileTooLargeError):
        asyncio.run(service.parse(b"pdf"))
