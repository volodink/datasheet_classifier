import asyncio
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import TypeVar

from ..errors import AnalysisError
from ..ports import DatasheetAnalyzer
from ..schemas import DatasheetResult, FieldVote, VoteMetadata

Pinout = tuple[str, frozenset[tuple[int, str]]]
T = TypeVar("T", str, Pinout)


def _normalize(value: str | None) -> str:
    return " ".join((value or "").split()).casefold()


def _pinout(result: DatasheetResult) -> Pinout | None:
    pins: dict[int, str] = {}
    for pin in result.pins:
        name = _normalize(pin.name)
        if pin.number is None or not name or pin.number in pins:
            return None
        pins[pin.number] = name
    if not pins:
        return None
    # Compare package and pins together: different package variants are not interchangeable.
    return _normalize(result.package), frozenset(pins.items())


def _tally(votes: Sequence[T], majority: int) -> tuple[T | None, FieldVote]:
    counts = Counter(votes)
    top = counts.most_common(1)
    agreement = top[0][1] if top else 0
    if agreement >= majority:
        return top[0][0], FieldVote(
            status="confirmed", agreeing_models=agreement, eligible_models=len(votes)
        )
    return None, FieldVote(
        status="disputed" if len(counts) > 1 else "insufficient_data",
        agreeing_models=agreement,
        eligible_models=len(votes),
    )


def _has_component_data(result: DatasheetResult) -> bool:
    data = result.model_dump(exclude={"source_pages", "confidence", "warnings", "vote", "regex_findings"})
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
        candidates: list[tuple[str, DatasheetResult]] = []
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
                candidates.append((model, result))
            else:
                unavailable.append(model)

        total = len(self._analyzers)
        if not candidates:
            raise AnalysisError(f"Ни одна из моделей ({total}) не вернула пригодный ответ")

        majority = total // 2 + 1
        identities = [part for _, result in candidates if (part := _normalize(result.part_number))]
        part, identity_vote = _tally(identities, majority)

        # A pinout may only be confirmed for a part that reached a majority.
        matching = [c for c in candidates if _normalize(c[1].part_number) == part] if part else []
        with_pinout = [
            (model, result, signature)
            for model, result in matching
            if (signature := _pinout(result)) is not None
        ]
        confirmed_pinout, pinout_vote = _tally([sig for _, _, sig in with_pinout], majority)
        if confirmed_pinout is not None:
            model, result = next(
                (m, r) for m, r, sig in with_pinout if sig == confirmed_pinout
            )
        elif with_pinout:
            # One whole answer, never a mixture of fields from different candidates.
            model, result, _ = with_pinout[0]
        else:
            model, result = (matching or candidates)[0]

        summary = (
            f"Голосование LLM: маркировка {identity_vote.agreeing_models}/{total} "
            f"({identity_vote.status}), распиновка {pinout_vote.agreeing_models}/{total} "
            f"({pinout_vote.status}). Выбран ответ: {model}."
        )
        warnings = [*result.warnings, summary]
        if pinout_vote.status != "confirmed":
            warnings.append("Распиновка не подтверждена большинством.")
        if unavailable:
            warnings.append(f"Без пригодного ответа: {', '.join(unavailable)}.")
        metadata = VoteMetadata(
            total_models=total,
            required_votes=majority,
            selected_model=model,
            unavailable_models=unavailable,
            identity=identity_vote,
            pinout=pinout_vote,
        )
        return result.model_copy(update={"warnings": warnings, "vote": metadata})
