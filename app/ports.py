from collections.abc import Sequence
from typing import Any, Protocol

from .models import ExtractedDocument
from .schemas import DatasheetResult


class DocumentExtractor(Protocol):
    def extract(self, data: bytes) -> ExtractedDocument:
        ...


class DatasheetAnalyzer(Protocol):
    async def analyze(self, text: str) -> DatasheetResult:
        ...


class PageTextReader(Protocol):
    def read_pages(self, data: bytes) -> Sequence[str]:
        ...


class PageRenderer(Protocol):
    def render(self, data: bytes, page_number: int, dpi: int) -> Any:
        ...


class OcrEngine(Protocol):
    def recognize(self, image: Any, languages: str) -> str:
        ...


class ChatGateway(Protocol):
    async def complete_json(
        self,
        messages: Sequence[dict[str, str]],
        model: str,
    ) -> str:
        ...
