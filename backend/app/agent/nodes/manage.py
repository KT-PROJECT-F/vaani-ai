"""Rule-based detection of booking-management actions."""

from typing import Literal

from app.agent.nodes.extract import contains_any
from app.agent.schemas import Language

BookingAction = Literal["cancel", "reschedule", "status"]


# A booking-related word must be present before an individual action
# can be treated as a booking-management request.
BOOKING_CONTEXT_KEYWORDS = [
    "booking",
    "appointment",
    "reservation",
    "బుకింగ్",
    "అపాయింట్మెంట్",
    "రిజర్వేషన్",
    "बुकिंग",
    "अपॉइंटमेंट",
    "रिजर्वेशन",
]


CANCEL_KEYWORDS = [
    "cancel",
    "cancellation",
    "cancelled",
    "canceled",
    "delete",
    "remove",
    "call off",
    "రద్దు",
    "రద్దుచేయ",
    "రద్దు చేయ",
    "క్యాన్సిల్",
    "క్యాన్సల్",
    "raddu",
    "raddu chey",
    "raddu cheyy",
    "cancel chey",
    "cancel cheyy",
    "cancel cheyyandi",
    "रद्द",
    "कैंसल",
    "कैंसिल",
    "रद्द करना",
    "rad kar do",
    "radd kar do",
    "radd karo",
    "booking hatao",
    "cancel kar do",
    "cancel karo",
]


RESCHEDULE_KEYWORDS = [
    "reschedule",
    "re-schedule",
    "postpone",
    "delay",
    "change",
    "move",
    "shift",
    "మళ్లీ షెడ్యూల్",
    "షెడ్యూల్ మార్చు",
    "తేదీ మార్చు",
    "సమయం మార్చు",
    "మార్చు",
    "మార్చండి",
    "మార్చాలి",
    "వాయిదా",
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


STATUS_KEYWORDS = [
    "status",
    "check",
    "track",
    "where",
    "when",
    "details",
    "confirmation",
    "update",
    "స్థితి",
    "ఎక్కడ",
    "ఎప్పుడు",
    "వివరాలు",
    "అప్డేట్",
    "ekkada",
    "eppudu",
    "vastaru",
    "vastadu",
    "details",
    "update",
    "स्थिति",
    "कहाँ",
    "कब",
    "जानकारी",
    "स्टेटस",
    "अपडेट",
    "kahan",
    "kab",
    "aayegi",
    "aayega",
    "aayenge",
    "jankari",
]


CANCEL_NEGATION_KEYWORDS = [
    "don't cancel",
    "dont cancel",
    "do not cancel",
    "never cancel",
    "don't delete",
    "do not delete",
    "రద్దు చేయవద్దు",
    "రద్దు చేయొద్దు",
    "క్యాన్సిల్ చేయవద్దు",
    "క్యాన్సిల్ చేయొద్దు",
    "రద్దు వద్దు",
    "रद्द मत",
    "मत रद्द",
    "कैंसल मत",
    "कैंसिल मत",
    "रद्द नहीं",
    "रद्द न करो",
    "रद्द न करें",
    "mat cancel",
    "cancel mat",
]


def detect_booking_action(message: str) -> BookingAction | None:
    """Detect a booking-management action only when booking context exists.

    Rescheduling takes priority over cancellation when both actions
    are requested. A combined cancellation-and-move request is also
    treated as a reschedule request.

    Negated cancellation requests return None. This prevents a future
    cancellation endpoint from acting on messages such as
    "don't cancel my booking".
    """
    text = message.lower().strip()

    if not text:
        return None

    # Never interpret a request not to cancel as a cancellation.
    if contains_any(text, CANCEL_NEGATION_KEYWORDS):
        return None

    has_booking_context = contains_any(text, BOOKING_CONTEXT_KEYWORDS)
    has_cancel = contains_any(text, CANCEL_KEYWORDS)
    has_reschedule = contains_any(text, RESCHEDULE_KEYWORDS)

    # Keep combined requests such as "cancel and move it to tomorrow"
    # working, even if the word "booking" is omitted.
    if has_cancel and has_reschedule:
        return "reschedule"

    # Individual actions require an explicit booking-related word.
    if not has_booking_context:
        return None

    if has_reschedule:
        return "reschedule"

    if has_cancel:
        return "cancel"

    if contains_any(text, STATUS_KEYWORDS):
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


def booking_action_reply(action: BookingAction, language: Language) -> str:
    """Return a short reply in the requested language.

    Mixed-language conversations use English replies.
    """
    reply_language = "en" if language == "mixed" else language
    return BOOKING_ACTION_REPLIES[action][reply_language]
