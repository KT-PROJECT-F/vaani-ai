"""Human-in-the-loop booking confirmation helpers."""

from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from app.agent.schemas import Language, ServiceRequest
from app.tools.pricing import estimate_price
from app.voice.confirm import parse_confirmation

ConfirmAction = Literal["confirmed", "declined", "ask_again", "give_up"]

IST = ZoneInfo("Asia/Kolkata")

CONFIRMATION_QUESTIONS: dict[str, dict[Language, str]] = {
    "question": {
        "en": "Please confirm: {service} with {provider} on {slot}{price}. Shall I book it?",
        "te": "దయచేసి నిర్ధారించండి: {provider} వద్ద {slot} న {service}{price}. బుక్ చేయనా?",
        "hi": "कृपया पुष्टि करें: {provider} के साथ {slot} को {service}{price}। क्या बुक कर दूँ?",
    },
}

CONFIRMATION_MESSAGES: dict[str, dict[Language, str]] = {
    "declined": {
        "en": "Okay, I won't book this service.",
        "te": "సరే, ఈ సేవను బుక్ చేయను.",
        "hi": "ठीक है, मैं यह सेवा बुक नहीं करूँगा।",
    },
    "ask_again": {
        "en": "I didn't catch that. Would you like me to book it?",
        "te": "మీ సమాధానం అర్థం కాలేదు. బుక్ చేయాలా?",
        "hi": "मुझे आपका जवाब समझ नहीं आया। क्या आप बुक करना चाहते हैं?",
    },
    "give_up": {
        "en": "I couldn't confirm your choice. Let's try again later.",
        "te": "మీ ఎంపికను నిర్ధారించలేకపోయాను. తర్వాత మళ్లీ ప్రయత్నిద్దాం.",
        "hi": "मैं आपकी पसंद की पुष्टि नहीं कर पाया। बाद में फिर कोशिश करते हैं।",
    },
}


def _language(language: Language) -> Language:
    """Use English for mixed-language conversations."""
    return "en" if language == "mixed" else language


def confirmation_question(
    request: ServiceRequest,
    provider_name: str,
    slot_start: datetime,
    language: Language,
) -> str:
    """Build a booking confirmation question with the slot displayed in IST."""
    selected_language = _language(language)
    service = request.service.replace("_", " ").title()
    slot = slot_start.astimezone(IST).strftime("%a %d %b, %I:%M %p")

    price_range = estimate_price(request.service, request.city) if request.city else None
    price = (
        f" (estimated price: ₹{price_range[0]}–₹{price_range[1]})"
        if price_range is not None
        else ""
    )

    return CONFIRMATION_QUESTIONS["question"][selected_language].format(
        service=service,
        provider=provider_name,
        slot=slot,
        price=price,
    )


def next_confirmation_step(
    reply: str,
    attempts: int,
    language: Language,
) -> tuple[ConfirmAction, str | None]:
    """Interpret a confirmation reply and return the next action and response."""
    parsed = parse_confirmation(reply)

    if parsed == "yes":
        return "confirmed", None

    selected_language = _language(language)

    if parsed == "no":
        return "declined", CONFIRMATION_MESSAGES["declined"][selected_language]

    if attempts >= 1:
        return "give_up", CONFIRMATION_MESSAGES["give_up"][selected_language]

    return "ask_again", CONFIRMATION_MESSAGES["ask_again"][selected_language]
