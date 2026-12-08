from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from ..dependencies import get_parsing_service
from ..errors import (
    AnalysisError,
    DocumentExtractionError,
    EmptyDocumentError,
    FileTooLargeError,
)
from ..schemas import DatasheetResult
from ..services.parsing import DatasheetParsingService

router = APIRouter(
    prefix="/api/v1/datasheets",
    tags=["datasheets"],
)


def _is_pdf(file: UploadFile) -> bool:
    filename = (file.filename or "").lower()
    return file.content_type == "application/pdf" or filename.endswith(".pdf")


@router.post("/parse", response_model=DatasheetResult)
async def parse_datasheet(
    file: UploadFile = File(...),
    service: DatasheetParsingService = Depends(get_parsing_service),
) -> DatasheetResult:
    if not _is_pdf(file):
        raise HTTPException(
            status_code=415,
            detail="Поддерживаются только PDF-файлы",
        )

    data = await file.read()
    try:
        return await service.parse(data)
    except FileTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except (DocumentExtractionError, EmptyDocumentError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except AnalysisError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
