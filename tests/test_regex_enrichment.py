import json

import fitz
from fastapi.testclient import TestClient

from app.adapters.llm import OpenAIChatGateway
from app.config import Settings
from app.dependencies import get_datasheet_analyzer, get_parsing_service
from app.main import app
from app.models import ExtractedPage
from app.schemas import DatasheetResult
from app.services.regex_enrichment import enrich


def test_fills_only_missing_fields_and_labels_ocr() -> None:
    result = DatasheetResult(part_number="X1", confidence=0.4)
    report = enrich(result, [ExtractedPage(3, "MPN: x1\nPackage: SOIC-8", via_ocr=True)])
    assert report.part_number == "X1"
    assert report.package == "SOIC-8"
    assert report.confidence == 0.4
    assert report.vote is None
    assert result.package is None
    assert [(x.field, x.status) for x in report.regex_findings] == [
        ("part_number", "matches"), ("package", "filled")
    ]
    assert report.regex_findings[1].evidence[0].model_dump() == {
        "value": "SOIC-8", "page": 3, "quote": "Package: SOIC-8", "source": "ocr"
    }


def test_conflicting_model_value_is_not_overwritten_or_used_to_fill_variant() -> None:
    report = enrich(
        DatasheetResult(part_number="X1"),
        [ExtractedPage(1, "Part Number: X2\nPackage: SOT-23")],
    )
    assert report.part_number == "X1"
    assert report.package is None
    assert [x.status for x in report.regex_findings] == ["conflict", "candidate"]


def test_multiple_explicit_models_and_unlabeled_mentions_do_not_fill() -> None:
    report = enrich(DatasheetResult(), [
        ExtractedPage(1, "PDF about X9\nPart Number: X1, X2\nPackage: see ordering table"),
        ExtractedPage(2, "Part Number: X1\nPackage: SOT-23"),
    ])
    assert report.part_number is None
    assert report.package is None
    assert [x.status for x in report.regex_findings] == ["ambiguous", "candidate"]


def test_different_labeled_values_are_ambiguous_across_pages() -> None:
    report = enrich(DatasheetResult(), [
        ExtractedPage(1, "Package: SOIC-8"),
        ExtractedPage(2, "Package: SOT-23"),
    ])
    assert report.package is None
    finding, = report.regex_findings
    assert finding.status == "ambiguous"
    assert [x.page for x in finding.evidence] == [1, 2]


def test_parse_pdf_enriches_json_without_adding_llm_votes(monkeypatch) -> None:
    async def complete_json(self, messages, model):
        assert '"regex_findings"' not in messages[0]["content"]
        return json.dumps({"part_number": "X1"})

    monkeypatch.setenv("OPENAI_BASE_URL", "https://llm.example.invalid/v1")
    monkeypatch.setenv("OPENAI_API_KEY", "test-token")
    monkeypatch.setenv("OPENAI_MODELS", '["a", "b", "c"]')
    monkeypatch.setattr("app.dependencies.get_settings", lambda: Settings(_env_file=None))
    monkeypatch.setattr(OpenAIChatGateway, "complete_json", complete_json)
    with fitz.open() as pdf:
        page = pdf.new_page()
        page.insert_text((50, 50), "Part Number: X1\nManufacturer: Example Components\nPackage: SOIC-8")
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
    assert body["manufacturer"] == "Example Components"
    assert body["package"] == "SOIC-8"
    assert body["vote"]["identity"]["agreeing_models"] == 3
    assert body["vote"]["total_models"] == 3
    assert body["vote"]["pinout"]["status"] == "insufficient_data"
    assert body["regex_findings"][-1] == {
        "field": "package", "status": "filled",
        "evidence": [{"value": "SOIC-8", "page": 1, "quote": "Package: SOIC-8", "source": "pdf_text"}],
    }
