import json
from openai import AsyncOpenAI
from .schemas import DatasheetResult

SYSTEM_PROMPT = """Ты инженер по анализу datasheet электронных компонентов.
Извлеки данные только из переданного текста. Не выдумывай значения.
Если поле отсутствует, оставь null, пустой список или пустой объект.
Верни только JSON по схеме DatasheetResult. confidence оценивай от 0 до 1."""

class DatasheetLLM:
    def __init__(self, base_url: str, api_key: str, model: str):
        self.client = AsyncOpenAI(base_url=base_url, api_key=api_key)
        self.model = model

    async def parse(self, text: str) -> DatasheetResult:
        response = await self.client.chat.completions.create(
            model=self.model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text[:120000]},
            ],
        )
        content = response.choices[0].message.content or "{}"
        return DatasheetResult.model_validate(json.loads(content))
