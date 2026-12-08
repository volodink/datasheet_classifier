import json

import fitz
from fastapi.testclient import TestClient

from app.adapters.llm import OpenAIChatGateway
from app.config import Settings
from app.dependencies import get_datasheet_analyzer, get_parsing_service
from app.main import app


def test_parse_pdf_with_models_from_environment(monkeypatch) -> None:
    calls: list[tuple[str, str]] = []

    async def complete_json(self, messages, model):
        calls.append((model, messages[-1]["content"]))
        assert '"vote"' not in messages[0]["content"]
        payload = {"part_number": "X1"}
        if model == "c":
            payload.update(package="SOT-23", pins=[{"number": 1, "name": "GND"}])
        return json.dumps(payload)

    monkeypatch.setenv("OPENAI_BASE_URL", "https://llm.example.invalid/v1")
    monkeypatch.setenv("OPENAI_API_KEY", "test-token")
    monkeypatch.setenv("OPENAI_MODELS", '["a", "b", "c"]')
    monkeypatch.setattr("app.dependencies.get_settings", lambda: Settings(_env_file=None))
    monkeypatch.setattr(OpenAIChatGateway, "complete_json", complete_json)

    with fitz.open() as pdf:
        page = pdf.new_page()
        page.insert_text((50, 50), "Datasheet for X1")
        data = pdf.tobytes()

    get_parsing_service.cache_clear()
    get_datasheet_analyzer.cache_clear()
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/datasheets/parse",
                files={"file": ("sample.pdf", data, "application/pdf")},
            )
    finally:
        get_parsing_service.cache_clear()
        get_datasheet_analyzer.cache_clear()

    assert response.status_code == 200
    body = response.json()
    assert body["part_number"] == "X1"
    assert body["package"] == "SOT-23"
    assert body["pins"][0]["name"] == "GND"
    assert body["vote"] == {
        "total_models": 3,
        "required_votes": 2,
        "selected_model": "c",
        "unavailable_models": [],
        "identity": {"status": "confirmed", "agreeing_models": 3, "eligible_models": 3},
        "pinout": {"status": "insufficient_data", "agreeing_models": 1, "eligible_models": 1},
    }
    assert [model for model, _ in calls] == ["a", "b", "c"]
    inputs = {text.strip() for _, text in calls}
    assert inputs == {"--- PAGE 1 ---\nDatasheet for X1"}


def test_service_is_healthy_but_does_not_send_pdf_without_a_configured_provider(monkeypatch):
    for name in ("OPENAI_BASE_URL", "OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_MODELS"):
        monkeypatch.delenv(name, raising=False)

    monkeypatch.setattr("app.dependencies.get_settings", lambda: Settings(_env_file=None))

    def unexpected_gateway(*args, **kwargs):
        raise AssertionError("Gateway must not be constructed")

    monkeypatch.setattr("app.dependencies.OpenAIChatGateway", unexpected_gateway)
    get_parsing_service.cache_clear()
    get_datasheet_analyzer.cache_clear()
    try:
        with TestClient(app) as client:
            assert client.get("/health").json() == {"status": "ok"}
            response = client.post(
                "/api/v1/datasheets/parse",
                files={"file": ("sample.pdf", b"sample", "application/pdf")},
            )
    finally:
        get_parsing_service.cache_clear()
        get_datasheet_analyzer.cache_clear()

    assert response.status_code == 503
    assert "OPENAI_BASE_URL" in response.json()["detail"]
