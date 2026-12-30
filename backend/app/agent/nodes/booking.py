"""Read-only booking status lookup for the agent."""

import logging
from collections.abc import Callable
from datetime import datetime
from typing import TypedDict
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.agent.schemas import Language
from app.agent.state import AgentState
from app.db.models import Booking, ChatSession, Provider, ProviderSlot, Service
from app.db.session import get_session_factory

logger = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata")


class BookingStatus(TypedDict):
    provider_name: str
    service_name: str
    slot_start: datetime
    status: str


BookingLookup = Callable[[UUID], BookingStatus | None]


def default_booking_lookup(session_id: UUID) -> BookingStatus | None:
    """Return the latest booking belonging to the session's user."""
    with get_session_factory()() as db:
        chat_session = db.get(ChatSession, session_id)

        if chat_session is None or chat_session.user_id is None:
            return None

        statement = (
            select(Booking, Provider, ProviderSlot, Service)
            .join(Provider, Booking.provider_id == Provider.id)
            .join(ProviderSlot, Booking.slot_id == ProviderSlot.id)
            .join(Service, Booking.service_code == Service.code)
            .where(Booking.user_id == chat_session.user_id)
            .order_by(Booking.created_at.desc(), Booking.id.desc())
            .limit(1)
        )

        result = db.execute(statement).first()

        if result is None:
            return None

        booking, provider, slot, service = result

        return {
            "provider_name": provider.name,
            "service_name": service.name,
            "slot_start": slot.starts_at,
            "status": booking.status,
        }


def _format_slot(slot_start: datetime) -> str:
    """Format a booking slot in Indian Standard Time."""
    if slot_start.tzinfo is None:
        slot_start = slot_start.replace(tzinfo=IST)
    else:
        slot_start = slot_start.astimezone(IST)

    return slot_start.strftime("%a, %d %b %Y at %I:%M %p IST")


def _status_reply(
    booking: BookingStatus,
    language: Language,
) -> str:
    """Build a booking-status response in the detected language."""
    slot = _format_slot(booking["slot_start"])
    provider = booking["provider_name"]
    service = booking["service_name"]
    status = booking["status"]

    if language == "te":
        return f"మీ బుకింగ్ వివరాలు: సేవ: {service}. సర్వీస్ ప్రొవైడర్: {provider}. సమయం: {slot}. స్థితి: {status}."

    if language == "hi":
        return (
            f"आपकी बुकिंग का विवरण: सेवा: {service}. "
            f"सेवा प्रदाता: {provider}. "
            f"समय: {slot}. स्थिति: {status}."
        )

    return (
        f"Your latest booking: Service: {service}. "
        f"Provider: {provider}. Slot: {slot}. Status: {status}."
    )


def booking_status_node(
    state: AgentState,
    booking_lookup: BookingLookup | None = None,
) -> AgentState:
    """Look up and report the current session user's latest booking."""
    session_id = state.get("session_id")
    language = state.get("language", "en")

    if session_id is None:
        if language == "te":
            reply = "మీ బుకింగ్ సెషన్‌ను గుర్తించలేకపోయాను. దయచేసి మీ సంభాషణను కొనసాగించండి."
        elif language == "hi":
            reply = "मैं आपका बुकिंग सेशन पहचान नहीं पा रहा हूँ। कृपया अपनी बातचीत जारी रखें।"
        else:
            reply = (
                "I can't identify your booking session. "
                "Please start or continue your booking conversation."
            )
        return {"reply": reply}

    lookup = booking_lookup or default_booking_lookup

    try:
        booking = lookup(session_id)
    except Exception:
        logger.exception("Booking status lookup failed")
        if language == "te":
            reply = "క్షమించండి, ప్రస్తుతం మీ బుకింగ్ స్థితిని తెలుసుకోలేకపోతున్నాను. దయచేసి మళ్లీ ప్రయత్నించండి."
        elif language == "hi":
            reply = "क्षमा करें, अभी आपकी बुकिंग की स्थिति नहीं देख पा रहा हूँ। कृपया फिर कोशिश करें।"
        else:
            reply = "Sorry, I can't check your booking status right now. Please try again."
        return {"reply": reply}

    if booking is None:
        if language == "te":
            reply = "ఈ సెషన్‌కు సంబంధించిన బుకింగ్ ఏదీ కనుగొనబడలేదు."
        elif language == "hi":
            reply = "इस सेशन से जुड़ी कोई बुकिंग नहीं मिली।"
        else:
            reply = "I couldn't find a booking linked to this session."
        return {"reply": reply}

    return {"reply": _status_reply(booking, language)}
