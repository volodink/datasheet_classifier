import json
from collections.abc import Sequence

from openai import AsyncOpenAI
from pydantic import ValidationError

from ..errors import AnalysisError
from ..ports import ChatGateway
from ..schemas import DatasheetResult


SYSTEM_PROMPT = """Ты инженер по анализу datasheet электронных компонентов.
Извлеки данные только из переданного текста. Не выдумывай значения.
Если поле отсутствует, оставь null, пустой список или пустой объект.
Верни только JSON по схеме DatasheetResult.
Для пинов указывай номер, имя и описание, если они есть.
confidence оценивай от 0 до 1."""


class OpenAIChatGateway:
    def __init__(self, base_url: str, api_key: str):
        self._client = AsyncOpenAI(base_url=base_url, api_key=api_key)

    async def complete_json(
        self,
        messages: Sequence[dict[str, str]],
        model: str,
    ) -> str:
        try:
            response = await self._client.chat.completions.create(
                model=model,
                temperature=0,
                response_format={"type": "json_object"},
                messages=list(messages),
            )
        except Exception as exc:
            raise AnalysisError("Не удалось получить ответ от LLM") from exc

        return response.choices[0].message.content or "{}"


class OpenAIDatasheetAnalyzer:
    def __init__(self, gateway: ChatGateway, model: str):
        self._gateway = gateway
        self._model = model

    async def analyze(self, text: str) -> DatasheetResult:
        raw_result = await self._gateway.complete_json(
            messages=(
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text[:120000]},
            ),
            model=self._model,
        )
        try:
            payload = json.loads(raw_result)
            return DatasheetResult.model_validate(payload)
        except (json.JSONDecodeError, ValidationError) as exc:
            raise AnalysisError("LLM вернула JSON, не соответствующий схеме") from exc
