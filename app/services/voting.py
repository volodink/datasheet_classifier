import asyncio
from collections import Counter
from collections.abc import Mapping

from ..errors import AnalysisError
from ..ports import DatasheetAnalyzer
from ..schemas import DatasheetResult

Vote = tuple[str, str, frozenset[tuple[int | None, str]]]


def _normalize(value: str | None) -> str:
    return " ".join((value or "").split()).casefold()


def _vote(result: DatasheetResult) -> Vote | None:
    part_number = _normalize(result.part_number)
    if not part_number:
        return None
    pinout = frozenset((pin.number, _normalize(pin.name)) for pin in result.pins)
    return part_number, _normalize(result.package), pinout


def _has_component_data(result: DatasheetResult) -> bool:
    data = result.model_dump(exclude={"source_pages", "confidence", "warnings"})
    return any(value.strip() if isinstance(value, str) else value for value in data.values())


class VotingDatasheetAnalyzer:
    def __init__(
        self,
        analyzers: Mapping[str, DatasheetAnalyzer],
        timeout_seconds: float,
    ) -> None:
        self._analyzers = dict(analyzers)
        self._timeout_seconds = timeout_seconds

    async def analyze(self, text: str) -> DatasheetResult:
        candidates: list[tuple[str, DatasheetResult, Vote | None]] = []
        unavailable: list[str] = []
        for model, analyzer in self._analyzers.items():
            try:
                result = await asyncio.wait_for(
                    analyzer.analyze(text), timeout=self._timeout_seconds
                )
            except (AnalysisError, TimeoutError):
                unavailable.append(model)
                continue

            if _has_component_data(result):
                candidates.append((model, result, _vote(result)))
            else:
                unavailable.append(model)

        total = len(self._analyzers)
        if not candidates:
            raise AnalysisError(f"Ни одна из моделей ({total}) не вернула пригодный ответ")

        votes = Counter(vote for _, _, vote in candidates if vote is not None)
        majority = total // 2 + 1
        decision = next(
            (
                (model, result, votes[vote])
                for model, result, vote in candidates
                if vote is not None and votes[vote] >= majority
            ),
            None,
        )
        if decision is None:
            model, result, _ = candidates[0]
            max_agreement = max(votes.values(), default=0)
            summary = (
                f"Голосование LLM: нет большинства ({max_agreement}/{total}). "
                f"Выбран ответ по приоритету: {model}."
            )
        else:
            model, result, agreement = decision
            summary = f"Голосование LLM: согласие {agreement}/{total}. Выбран ответ: {model}."

        warnings = [*result.warnings, summary]
        if unavailable:
            warnings.append(f"Без пригодного ответа: {', '.join(unavailable)}.")
        return result.model_copy(update={"warnings": warnings})
