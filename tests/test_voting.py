import asyncio

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.errors import AnalysisError
from app.schemas import DatasheetResult, Pin
from app.services.voting import VotingDatasheetAnalyzer


class StubAnalyzer:
    def __init__(self, result: DatasheetResult | Exception) -> None:
        self.result = result
        self.inputs: list[str] = []

    async def analyze(self, text: str) -> DatasheetResult:
        self.inputs.append(text)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def test_selects_complete_response_from_majority() -> None:
    pins = [Pin(number=1, name="VOUT"), Pin(number=2, name="GND")]
    first = StubAnalyzer(DatasheetResult(part_number="AD8665", package="SOIC", pins=pins))
    second = StubAnalyzer(
        DatasheetResult(
            part_number="AD8665",
            package="SOT-23",
            pins=pins,
            description="Описание второй модели",
        )
    )
    third = StubAnalyzer(
        DatasheetResult(
            part_number=" ad8665 ",
            package="sot-23",
            pins=[Pin(number=2, name="gnd", description="Ground"), pins[0]],
        )
    )
    voting = VotingDatasheetAnalyzer({"a": first, "b": second, "c": third}, 10)

    result = asyncio.run(voting.analyze("same source text"))

    assert result.package == "SOT-23"
    assert result.pins == pins
    assert result.description == "Описание второй модели"
    assert result.warnings == ["Голосование LLM: согласие 2/3. Выбран ответ: b."]
    assert second.result.warnings == []
    assert first.inputs == second.inputs == third.inputs == ["same source text"]


def test_uses_priority_when_pinouts_disagree_and_a_model_fails() -> None:
    first = StubAnalyzer(DatasheetResult(part_number="X1", pins=[Pin(number=1, name="GND")]))
    second = StubAnalyzer(DatasheetResult(part_number="X1", pins=[Pin(number=1, name="VCC")]))
    broken = StubAnalyzer(AnalysisError("unavailable"))
    voting = VotingDatasheetAnalyzer({"a": first, "b": second, "c": broken}, 10)

    result = asyncio.run(voting.analyze("source"))

    assert result.pins[0].name == "GND"
    assert "нет большинства (1/3)" in result.warnings[0]
    assert result.warnings[1] == "Без пригодного ответа: c."


def test_failed_models_do_not_reduce_majority_threshold() -> None:
    single = StubAnalyzer(DatasheetResult(part_number="X1"))
    failure = StubAnalyzer(AnalysisError("unavailable"))
    empty = StubAnalyzer(DatasheetResult(confidence=0.9))
    voting = VotingDatasheetAnalyzer({"a": single, "b": failure, "c": empty}, 10)

    result = asyncio.run(voting.analyze("source"))

    assert "нет большинства (1/3)" in result.warnings[0]
    assert result.warnings[1] == "Без пригодного ответа: b, c."


def test_raises_analysis_error_when_all_answers_are_unusable() -> None:
    voting = VotingDatasheetAnalyzer(
        {"a": StubAnalyzer(TimeoutError()), "b": StubAnalyzer(DatasheetResult())}, 10
    )

    with pytest.raises(AnalysisError):
        asyncio.run(voting.analyze("source"))


@pytest.mark.parametrize("value", ['[" a ","a"]', '["  "]'])
def test_rejects_duplicate_and_blank_model_ids(monkeypatch, value: str) -> None:
    monkeypatch.setenv("OPENAI_MODELS", value)

    with pytest.raises(ValidationError, match="unique, non-empty IDs"):
        Settings(_env_file=None)
