from functools import lru_cache

from .adapters.llm import OpenAIChatGateway, OpenAIDatasheetAnalyzer
from .adapters.pdf import (
    PyMuPdfPageRenderer,
    PypdfPageTextReader,
    TesseractOcrEngine,
)
from .config import get_settings
from .ports import DatasheetAnalyzer, DocumentExtractor
from .services.document_extraction import PdfDocumentExtractor
from .services.parsing import DatasheetParsingService
from .services.voting import VotingDatasheetAnalyzer


@lru_cache
def get_document_extractor() -> DocumentExtractor:
    settings = get_settings()
    return PdfDocumentExtractor(
        text_reader=PypdfPageTextReader(),
        renderer=PyMuPdfPageRenderer(),
        ocr_engine=TesseractOcrEngine(),
        ocr_languages=settings.ocr_languages,
        ocr_dpi=settings.ocr_dpi,
    )


@lru_cache
def get_datasheet_analyzer() -> DatasheetAnalyzer:
    settings = get_settings()
    gateway = OpenAIChatGateway(
        base_url=settings.openai_base_url,
        api_key=settings.openai_api_key,
    )
    models = settings.openai_models or [settings.openai_model]
    if len(models) == 1:
        return OpenAIDatasheetAnalyzer(gateway=gateway, model=models[0])

    return VotingDatasheetAnalyzer(
        analyzers={
            model: OpenAIDatasheetAnalyzer(gateway=gateway, model=model)
            for model in models
        },
        timeout_seconds=settings.voting_model_timeout_seconds,
    )


@lru_cache
def get_parsing_service() -> DatasheetParsingService:
    settings = get_settings()
    return DatasheetParsingService(
        extractor=get_document_extractor(),
        analyzer=get_datasheet_analyzer(),
        max_file_size_bytes=settings.max_file_size_mb * 1024 * 1024,
    )
