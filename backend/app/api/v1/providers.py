from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session

from app.api.ratelimit import limiter
from app.core.config import get_settings
from app.db.session import get_db
from app.schemas.api import ProviderOut, ProviderSlotOut
from app.tools.booking import BookingError, list_available_slots
from app.tools.providers import search_providers

settings = get_settings()

router = APIRouter()


@router.get("/providers", response_model=list[ProviderOut])
@limiter.limit(settings.providers_rate_limit)
def list_providers(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[str, Query(examples=["plumber"])],
    city: Annotated[str, Query(examples=["Vijayawada"])],
    limit: Annotated[int, Query(ge=1, le=50)] = 5,
) -> list[ProviderOut]:
    providers = search_providers(db, service=service, city=city, limit=limit)
    return [ProviderOut.model_validate(p) for p in providers]


@router.get(
    "/providers/{provider_id}/slots",
    response_model=list[ProviderSlotOut],
    responses={404: {"description": "Provider not found"}},
)
@limiter.limit(settings.providers_rate_limit)
def list_provider_slots(
    request: Request,
    response: Response,
    provider_id: int,
    db: Annotated[Session, Depends(get_db)],
) -> list[ProviderSlotOut]:
    try:
        slots = list_available_slots(db, provider_id)
    except BookingError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    return [
        ProviderSlotOut(
            slot_id=slot.id,
            starts_at=slot.starts_at,
            ends_at=slot.ends_at,
        )
        for slot in slots
    ]
