from fastapi import FastAPI

from .api.routes import router as datasheet_router
from .config import get_settings

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.3.0")

app.include_router(datasheet_router)


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
