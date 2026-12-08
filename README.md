# Datasheet Classifier API

FastAPI-сервис для загрузки datasheet и извлечения структурированных данных в JSON.

## Архитектура

Проект разделён на независимые слои:

- `api` — HTTP-адаптер FastAPI;
- `services` — прикладная логика разбора datasheet;
- `ports.py` — интерфейсы между слоями;
- `adapters` — реализации для PDF, Tesseract OCR и OpenAI-compatible API;
- `schemas.py` — публичная схема ответа;
- `config.py` — конфигурация приложения.

Основная логика не зависит от FastAPI, Tesseract, PyMuPDF или SDK OpenAI. Их можно заменить через зависимости и адаптеры.

## Запуск

~~~bash
cp .env.example .env
docker compose up --build
~~~

Swagger: http://localhost:8000/docs

## LM Studio

LM Studio должен быть запущен на машине, где работает Docker, с включённым локальным сервером.

В `.env` указывается OpenAI-compatible endpoint:

~~~env
OPENAI_BASE_URL=http://host.docker.internal:1234/v1
OPENAI_API_KEY=lm-studio
OPENAI_MODEL=имя-загруженной-модели
~~~

Если LM Studio использует порт `1235`, измените только порт:

~~~env
OPENAI_BASE_URL=http://host.docker.internal:1235/v1
~~~

## API

~~~bash
curl -X POST http://localhost:8000/api/v1/datasheets/parse \
  -F "file=@AD8665.pdf"
~~~

Сервис:

1. извлекает текстовый слой PDF;
2. для страниц без текста запускает OCR Tesseract (`rus+eng`);
3. отправляет объединённый текст в локальную LLM;
4. возвращает структурированный JSON.

## Тесты

~~~bash
pip install -r requirements.txt
pytest
~~~
