from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ExtractedPage:
    number: int
    text: str
    via_ocr: bool = False


@dataclass(frozen=True, slots=True)
class ExtractedDocument:
    text: str
    page_count: int
    ocr_pages: tuple[int, ...] = ()
    pages: tuple[ExtractedPage, ...] = ()
