from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .api.routes import router as datasheet_router
from .config import get_settings
from .errors import AnalysisNotConfiguredError

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.3.0")

app.include_router(datasheet_router)


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.exception_handler(AnalysisNotConfiguredError)
async def analysis_not_configured(
    _request: Request, exc: AnalysisNotConfiguredError,
) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(exc)})
