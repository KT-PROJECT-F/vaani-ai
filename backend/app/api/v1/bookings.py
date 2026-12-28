from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.api.ratelimit import limiter
from app.core.config import get_settings
from app.db.session import get_db
from app.schemas.api import BookingIn, BookingOut
from app.tools.booking import BookingError, cancel_booking, create_booking

settings = get_settings()

router = APIRouter()


@router.post(
    "/bookings",
    response_model=BookingOut,
    status_code=201,
    responses={
        404: {"description": "Provider, slot, or chat session not found"},
        409: {"description": "Slot is already booked"},
    },
)
@limiter.limit(settings.providers_rate_limit)
def post_booking(
    request: Request,
    response: Response,
    body: BookingIn,
    db: Annotated[Session, Depends(get_db)],
) -> BookingOut:
    try:
        result = create_booking(db, body)
    except BookingError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    return BookingOut(
        booking_id=result.booking_id,
        status=result.status,
        provider=result.provider,
        slot={
            "slot_id": result.slot.id,
            "starts_at": result.slot.starts_at,
            "ends_at": result.slot.ends_at,
        },
    )


@router.post(
    "/bookings/{booking_id}/cancel",
    response_model=BookingOut,
    responses={
        404: {"description": "Booking not found"},
        409: {"description": "Booking cannot be cancelled from its current status"},
    },
)
@limiter.limit(settings.providers_rate_limit)
def post_cancel_booking(
    request: Request,
    response: Response,
    booking_id: int,
    db: Annotated[Session, Depends(get_db)],
) -> BookingOut:
    try:
        result = cancel_booking(db, booking_id)
    except BookingError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    return BookingOut(
        booking_id=result.booking_id,
        status=result.status,
        provider=result.provider,
        slot={
            "slot_id": result.slot.id,
            "starts_at": result.slot.starts_at,
            "ends_at": result.slot.ends_at,
        },
    )
