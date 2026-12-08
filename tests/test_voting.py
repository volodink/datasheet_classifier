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
    assert result.vote is not None
    assert result.vote.selected_model == "b"
    assert result.vote.identity.model_dump() == {
        "status": "confirmed", "agreeing_models": 3, "eligible_models": 3
    }
    assert result.vote.pinout.model_dump() == {
        "status": "confirmed", "agreeing_models": 2, "eligible_models": 3
    }
    assert second.result.warnings == []
    assert first.inputs == second.inputs == third.inputs == ["same source text"]


def test_uses_priority_when_pinouts_disagree_and_a_model_fails() -> None:
    first = StubAnalyzer(DatasheetResult(part_number="X1", pins=[Pin(number=1, name="GND")]))
    second = StubAnalyzer(DatasheetResult(part_number="X1", pins=[Pin(number=1, name="VCC")]))
    broken = StubAnalyzer(AnalysisError("unavailable"))
    voting = VotingDatasheetAnalyzer({"a": first, "b": second, "c": broken}, 10)

    result = asyncio.run(voting.analyze("source"))

    assert result.pins[0].name == "GND"
    assert result.vote is not None
    assert result.vote.identity.status == "confirmed"
    assert result.vote.pinout.status == "disputed"
    assert result.vote.pinout.agreeing_models == 1
    assert result.vote.unavailable_models == ["c"]
    assert result.warnings[-1] == "Без пригодного ответа: c."


def test_failed_models_do_not_reduce_majority_threshold() -> None:
    single = StubAnalyzer(DatasheetResult(part_number="X1"))
    failure = StubAnalyzer(AnalysisError("unavailable"))
    empty = StubAnalyzer(DatasheetResult(confidence=0.9))
    voting = VotingDatasheetAnalyzer({"a": single, "b": failure, "c": empty}, 10)

    result = asyncio.run(voting.analyze("source"))

    assert result.vote is not None
    assert result.vote.required_votes == 2
    assert result.vote.identity.status == "insufficient_data"
    assert result.vote.identity.agreeing_models == 1
    assert result.vote.pinout.eligible_models == 0
    assert result.vote.unavailable_models == ["b", "c"]



def test_incomplete_pin_entries_cannot_form_a_majority() -> None:
    partial = DatasheetResult(part_number="X1", pins=[Pin(number=1, name=" ")])
    voting = VotingDatasheetAnalyzer(
        {"a": StubAnalyzer(partial), "b": StubAnalyzer(partial)}, 10
    )

    result = asyncio.run(voting.analyze("source"))

    assert result.vote is not None
    assert result.vote.identity.status == "confirmed"
    assert result.vote.pinout.status == "insufficient_data"
    assert result.vote.pinout.eligible_models == 0


def test_pinout_from_another_part_is_not_used_for_identity_majority() -> None:
    empty = DatasheetResult(part_number="X1")
    detailed = DatasheetResult(part_number="X2", pins=[Pin(number=1, name="GND")])
    voting = VotingDatasheetAnalyzer(
        {"a": StubAnalyzer(detailed), "b": StubAnalyzer(empty), "c": StubAnalyzer(empty)}, 10
    )

    result = asyncio.run(voting.analyze("source"))

    assert result.part_number == "X1"
    assert result.pins == []
    assert result.vote is not None
    assert result.vote.identity.status == "confirmed"
    assert result.vote.pinout.eligible_models == 0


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
