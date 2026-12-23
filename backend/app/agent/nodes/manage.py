"""Rule-based detection of booking-management actions."""

from typing import Literal

from app.agent.nodes.extract import contains_any

BookingAction = Literal["cancel", "reschedule", "status"]


# English keywords and phrases.
CANCEL_KEYWORDS = [
    "cancel",
    "cancellation",
    "cancelled",
    "canceled",
    "call off",
    "delete booking",
    "remove booking",
]

RESCHEDULE_KEYWORDS = [
    "reschedule",
    "re-schedule",
    "postpone",
    "delay my booking",
    "move it to",
    "change my booking",
    "change booking",
    "move my booking",
    "move booking",
    "shift my booking",
    "shift booking",
    "change appointment",
    "change the date",
    "change the time",
]

STATUS_KEYWORDS = [
    "booking status",
    "check my booking",
    "check booking",
    "track my booking",
    "track booking",
    "where is my booking",
    "when is my booking",
    "when will my booking",
    "booking update",
    "booking details",
    "booking confirmation",
    "when will the plumber arrive",
    "when will the technician arrive",
]


# Telugu keywords: native script and romanized.
CANCEL_TE_KEYWORDS = [
    "రద్దు",
    "రద్దుచేయ",
    "రద్దు చేయ",
    "క్యాన్సిల్",
    "తొలగించు",
    "raddu",
    "raddu chey",
    "raddu cheyy",
    "cancel chey",
    "cancel cheyy",
    "cancel cheyyandi",
    "booking teesey",
]

RESCHEDULE_TE_KEYWORDS = [
    "మళ్లీ షెడ్యూల్",
    "షెడ్యూల్ మార్చు",
    "తేదీ మార్చు",
    "సమయం మార్చు",
    "వాయిదా",
    "మార్చండి",
    "మార్చాలి",
    "malli schedule",
    "schedule marchu",
    "date marchu",
    "time marchu",
    "re schedule chey",
    "reschedule chey",
    "reschedule cheyyandi",
    "repu ki marchu",
    "repu ki shift",
    "vaayida",
]

STATUS_TE_KEYWORDS = [
    "బుకింగ్ స్థితి",
    "నా బుకింగ్ ఎక్కడ",
    "బుకింగ్ ఎప్పుడు",
    "ఎప్పుడు వస్తారు",
    "ఎప్పుడు వస్తాడు",
    "బుకింగ్ వివరాలు",
    "బుకింగ్ అప్డేట్",
    "బుకింగ్ అప్డేట్",
    "నా బుకింగ్",
    "booking status",
    "na booking ekkada",
    "na booking eppudu",
    "booking eppudu",
    "eppudu vastaru",
    "eppudu vastadu",
    "booking details",
    "booking update",
    "booking confirm ayinda",
    "booking confirm ayyinda",
]


# Hindi keywords: native script and romanized.
CANCEL_HI_KEYWORDS = [
    "रद्द",
    "रद्द करो",
    "रद्द कर दो",
    "बुकिंग हटाओ",
    "बुकिंग कैंसल",
    "कैंसिल",
    "रद्द करना",
    "rad kar do",
    "radd kar do",
    "radd karo",
    "booking cancel karo",
    "booking radd karo",
    "booking hatao",
    "cancel kar do",
    "cancel karo",
]

RESCHEDULE_HI_KEYWORDS = [
    "दोबारा शेड्यूल",
    "रीशेड्यूल",
    "तारीख बदल",
    "समय बदल",
    "बुकिंग बदल",
    "आगे बढ़ाओ",
    "बाद में करो",
    "टाल दो",
    "बदलना है",
    "बदल दो",
    "बदलें",
    "बदल दीजिए",
    "कल के लिए बदल",
    "तारीख बदल",
    "समय बदल",
    "date badal",
    "samay badal",
    "tarikh badal",
    "booking badal",
    "reschedule karo",
    "reschedule kar do",
    "booking shift karo",
    "aage badhao",
    "baad mein karo",
    "taal do",
    "time change karo",
]

STATUS_HI_KEYWORDS = [
    "बुकिंग की स्थिति",
    "मेरी बुकिंग कहाँ",
    "मेरी बुकिंग कब",
    "बुकिंग कब आएगी",
    "कब आएगा",
    "कब आएंगे",
    "बुकिंग का स्टेटस",
    "बुकिंग की जानकारी",
    "बुकिंग अपडेट",
    "booking status",
    "meri booking kahan",
    "meri booking kab",
    "booking kab aayegi",
    "booking kab aayega",
    "kab aayega",
    "kab aayenge",
    "booking ka status",
    "booking ki jankari",
    "booking update",
]


def detect_booking_action(message: str) -> BookingAction | None:
    """Detect whether a message asks to cancel, reschedule, or check a booking.

    Reschedule takes priority when a message contains both cancel
    and reschedule keywords.
    """
    text = message.lower().strip()

    if not text:
        return None

    # Rescheduling takes priority over cancellation.
    if (
        contains_any(text, RESCHEDULE_KEYWORDS)
        or contains_any(text, RESCHEDULE_TE_KEYWORDS)
        or contains_any(text, RESCHEDULE_HI_KEYWORDS)
    ):
        return "reschedule"

    if (
        contains_any(text, CANCEL_KEYWORDS)
        or contains_any(text, CANCEL_TE_KEYWORDS)
        or contains_any(text, CANCEL_HI_KEYWORDS)
    ):
        return "cancel"

    if (
        contains_any(text, STATUS_KEYWORDS)
        or contains_any(text, STATUS_TE_KEYWORDS)
        or contains_any(text, STATUS_HI_KEYWORDS)
    ):
        return "status"

    return None


# Short replies for future use by the manage_booking agent node.
BOOKING_ACTION_REPLIES: dict[str, dict[str, str]] = {
    "cancel": {
        "en": "I can help cancel your booking. Shall I proceed?",
        "te": "మీ బుకింగ్‌ను రద్దు చేయడంలో సహాయం చేస్తాను. కొనసాగించనా?",
        "hi": "मैं आपकी बुकिंग रद्द करने में मदद कर सकता हूँ। क्या आगे बढ़ूँ?",
    },
    "reschedule": {
        "en": "I can help reschedule your booking. What date and time would you prefer?",
        "te": "మీ బుకింగ్ సమయాన్ని మార్చడంలో సహాయం చేస్తాను. మీకు ఏ తేదీ, సమయం కావాలి?",
        "hi": "मैं आपकी बुकिंग का समय बदलने में मदद कर सकता हूँ। आप कौन सी तारीख और समय चाहेंगे?",
    },
    "status": {
        "en": "I can help check your booking status.",
        "te": "మీ బుకింగ్ స్థితిని తెలుసుకోవడంలో సహాయం చేస్తాను.",
        "hi": "मैं आपकी बुकिंग की स्थिति जानने में मदद कर सकता हूँ।",
    },
}


def booking_action_reply(
    action: BookingAction,
    language: Literal["en", "te", "hi", "mixed"],
) -> str:
    """Return a short reply in the requested language.

    Mixed-language conversations use English replies.
    """
    reply_language = "en" if language == "mixed" else language
    return BOOKING_ACTION_REPLIES[action][reply_language]
