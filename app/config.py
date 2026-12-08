from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "datasheet-classifier"
    openai_base_url: str = "http://host.docker.internal:1234/v1"
    openai_api_key: str = "lm-studio"
    openai_model: str = "local-model"
    max_file_size_mb: int = Field(default=50, gt=0)
    ocr_languages: str = "rus+eng"
    ocr_dpi: int = Field(default=200, gt=0)

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
