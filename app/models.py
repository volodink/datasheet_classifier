from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ExtractedDocument:
    text: str
    page_count: int
    ocr_pages: tuple[int, ...] = ()
