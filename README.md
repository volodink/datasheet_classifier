# Datasheet Classifier API

FastAPI-сервис для загрузки datasheet и извлечения структурированных данных в JSON.

## Запуск

```bash
cp .env.example .env
docker compose up --build
```

Swagger: http://localhost:8000/docs

## API

```bash
curl -X POST http://localhost:8000/api/v1/datasheets/parse -F "file=@AD8665.pdf"
```

Сервис работает с OpenAI-compatible API: LM Studio, vLLM, Ollama или OpenAI API.
