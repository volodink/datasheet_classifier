from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "datasheet-classifier"
    openai_base_url: str = "http://host.docker.internal:1234/v1"
    openai_api_key: str = "lm-studio"
    openai_model: str = "local-model"
    openai_models: list[str] = Field(default_factory=list)
    voting_model_timeout_seconds: float = Field(default=180, gt=0, allow_inf_nan=False)
    max_file_size_mb: int = Field(default=50, gt=0)
    ocr_languages: str = "rus+eng"
    ocr_dpi: int = Field(default=200, gt=0)

    @field_validator("openai_models")
    @classmethod
    def validate_openai_models(cls, value: list[str]) -> list[str]:
        model_ids = [model_id.strip() for model_id in value]
        if not all(model_ids) or len(set(model_ids)) != len(model_ids):
            raise ValueError("OPENAI_MODELS must contain unique, non-empty IDs")
        return model_ids

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
