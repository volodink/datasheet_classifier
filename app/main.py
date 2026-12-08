from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic_settings import BaseSettings, SettingsConfigDict

from .extractor import extract_pdf_text
from .llm_client import DatasheetLLM
from .schemas import DatasheetResult


class Settings(BaseSettings):
    app_name: str = "datasheet-classifier"
    openai_base_url: str = "http://host.docker.internal:1234/v1"
    openai_api_key: str = "lm-studio"
    openai_model: str = "local-model"
    max_file_size_mb: int = 50
    ocr_languages: str = "rus+eng"
    ocr_dpi: int = 200
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)


settings = Settings()
app = FastAPI(title=settings.app_name, version="0.2.0")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/api/v1/datasheets/parse", response_model=DatasheetResult)
async def parse_datasheet(file: UploadFile = File(...)):
    if file.content_type != "application/pdf":
        raise HTTPException(415, "Пока поддерживаются только PDF-файлы")

    data = await file.read()
    if len(data) > settings.max_file_size_mb * 1024 * 1024:
        raise HTTPException(413, "Файл слишком большой")

    try:
        text, page_count, ocr_pages = extract_pdf_text(
            data,
            ocr_languages=settings.ocr_languages,
            ocr_dpi=settings.ocr_dpi,
        )
    except Exception as exc:
        raise HTTPException(422, f"Не удалось прочитать PDF или выполнить OCR: {exc}") from exc

    if not text.strip():
        raise HTTPException(422, "Не удалось извлечь текст из PDF даже через OCR")

    try:
        result = await DatasheetLLM(
            settings.openai_base_url, settings.openai_api_key, settings.openai_model
        ).parse(text)
    except Exception as exc:
        raise HTTPException(502, f"Ошибка LLM: {exc}") from exc

    result.source_pages = sorted(set(result.source_pages or []) | set(ocr_pages))
    if not result.source_pages:
        result.source_pages = list(range(1, page_count + 1))
    if ocr_pages:
        result.warnings.append(
            f"Для страниц выполнено OCR: {', '.join(map(str, ocr_pages))}"
        )
    return result
