from typing import Annotated

from fastapi import (
    APIRouter,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
)
from starlette.concurrency import run_in_threadpool

from app.api.image_upload import ImageUploadRoute
from app.api.ratelimit import limiter
from app.core.config import get_settings
from app.llm.vision import SUPPORTED_IMAGE_TYPES, diagnose_photo
from app.schemas.api import ImageOut

settings = get_settings()

router = APIRouter(route_class=ImageUploadRoute)


@router.post(
    "/image",
    response_model=ImageOut,
    responses={
        400: {"description": "Empty image or invalid multipart request"},
        413: {"description": "Image file too large"},
        415: {"description": "Unsupported image file type"},
        429: {"description": "Rate limit exceeded"},
        503: {"description": "Photo diagnosis unavailable"},
    },
)
@limiter.limit(settings.image_rate_limit)
async def image(
    request: Request,
    response: Response,
    file: UploadFile,
    note: Annotated[str, Form(max_length=500)] = "",
) -> ImageOut:
    content_type = (file.content_type or "").lower().partition(";")[0].strip()

    if content_type not in SUPPORTED_IMAGE_TYPES:
        raise HTTPException(
            status_code=415,
            detail="Unsupported image file type",
        )

    max_image_bytes = get_settings().max_image_mb * 1024 * 1024
    image_bytes = await file.read(max_image_bytes + 1)

    if not image_bytes:
        raise HTTPException(
            status_code=400,
            detail="Empty image file",
        )

    if len(image_bytes) > max_image_bytes:
        raise HTTPException(
            status_code=413,
            detail="Image file too large",
        )

    try:
        diagnosis = await run_in_threadpool(
            diagnose_photo,
            image_bytes,
            content_type,
            note,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Photo diagnosis unavailable",
        ) from exc

    if diagnosis is None:
        raise HTTPException(
            status_code=503,
            detail="Photo diagnosis unavailable",
        )

    return ImageOut(**diagnosis.model_dump())
