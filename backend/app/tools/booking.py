"""Database operations for provider slots and bookings."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import Booking, ChatSession, Provider, ProviderSlot, User, utcnow
from app.schemas.api import BookingIn


class BookingError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class BookingResult:
    booking_id: int
    status: str
    provider: Provider
    slot: ProviderSlot


def _is_past(starts_at: datetime, now: datetime) -> bool:
    if starts_at.tzinfo is None:
        starts_at = starts_at.replace(tzinfo=UTC)
    return starts_at <= now


def list_available_slots(
    db: Session,
    provider_id: int,
    limit: int = 20,
) -> list[ProviderSlot]:
    if db.get(Provider, provider_id) is None:
        raise BookingError(404, "Provider not found")

    return list(
        db.scalars(
            select(ProviderSlot)
            .where(
                ProviderSlot.provider_id == provider_id,
                ProviderSlot.is_booked.is_(False),
                ProviderSlot.starts_at > utcnow(),
            )
            .order_by(ProviderSlot.starts_at)
            .limit(limit)
        )
    )


def _get_or_create_session_user(db: Session, session_id: UUID | None) -> User:
    if session_id is None:
        chat_session = ChatSession()
        db.add(chat_session)
        db.flush()
    else:
        existing_session = db.get(ChatSession, session_id)
        if existing_session is None:
            raise BookingError(404, "Chat session not found")
        chat_session = existing_session

    chat_session.last_seen_at = utcnow()
    if chat_session.user_id is not None:
        user = db.get(User, chat_session.user_id)
        if user is not None:
            return user

    user = User()
    db.add(user)
    db.flush()
    chat_session.user_id = user.id
    return user


def create_booking(db: Session, request: BookingIn) -> BookingResult:
    now = utcnow()

    with db.begin():
        slot_update = db.execute(
            update(ProviderSlot)
            .where(
                ProviderSlot.id == request.slot_id,
                ProviderSlot.provider_id == request.provider_id,
                ProviderSlot.is_booked.is_(False),
                ProviderSlot.starts_at > now,
            )
            .values(is_booked=True)
            .returning(ProviderSlot.id)
        )

        if slot_update.scalar_one_or_none() is None:
            provider = db.get(Provider, request.provider_id)
            if provider is None:
                raise BookingError(404, "Provider not found")

            slot = db.get(ProviderSlot, request.slot_id)
            if slot is None:
                raise BookingError(404, "Slot not found")
            if slot.provider_id != request.provider_id:
                raise BookingError(422, "Slot does not belong to provider")
            if _is_past(slot.starts_at, now):
                raise BookingError(422, "Slot is in the past")
            if slot.is_booked:
                raise BookingError(409, "Slot is already booked")
            raise BookingError(409, "Slot is no longer available")

        provider = db.get(Provider, request.provider_id)
        slot = db.get(ProviderSlot, request.slot_id)
        if provider is None:
            raise BookingError(404, "Provider not found")
        if slot is None:
            raise BookingError(404, "Slot not found")
        if provider.service_code != request.service:
            raise BookingError(422, "Service does not match provider")
        if provider.city != request.city:
            raise BookingError(422, "City does not match provider")

        user = _get_or_create_session_user(db, request.session_id)
        booking = Booking(
            user_id=user.id,
            provider_id=provider.id,
            slot_id=slot.id,
            service_code=request.service,
            problem=request.problem,
            urgency=request.urgency,
            city=request.city,
            area=request.area,
            status="pending",
        )
        db.add(booking)
        db.flush()

        result = BookingResult(
            booking_id=booking.id,
            status=booking.status,
            provider=provider,
            slot=slot,
        )

    return result
