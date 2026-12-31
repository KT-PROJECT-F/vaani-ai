"""Rule-based detection of booking-management actions."""

import re
from typing import Literal

from app.agent.nodes.extract import contains_any
from app.agent.schemas import Language

BookingAction = Literal["cancel", "reschedule", "status"]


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
    "confirmed",
    "latest",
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


# The negation must sit right next to the cancel word, so a "not" in another
# part of the message does not hide a real cancellation.
NEGATED_CANCEL_PATTERNS = [
    # English: "don't cancel", "do not want to cancel", "don't call off"
    r"\b(?:don't|dont|do not|doesn't|doesnt|didn't|didnt|never)"
    r"(?:\s+(?:want|wish|need|to|please|ever)){0,3}"
    r"\s+(?:cancel|delete|remove|call off)\b",
    # Hindi: "रद्द मत करो", "रद्द न करें", "रद्द नहीं करना", "मत रद्द करो"
    r"(?:रद्द|कैंसल|कैंसिल)\s+(?:करना\s+)?(?:मत|नहीं|ना|न)(?=\s|$)",
    r"(?:मत|नहीं)\s+(?:रद्द|कैंसल|कैंसिल)",
    # Romanized Hindi: "cancel nahi karna", "cancel na karo", "mat cancel karo"
    r"\b(?:cancel|delete|remove|radd|rad)\s+(?:karna\s+)?(?:nahi|nahin|mat|na(?=\s+kar))\b",
    r"\b(?:mat|nahi|nahin)\s+(?:cancel|delete|remove|radd|rad)\b",
    # Telugu: "రద్దు చేయవద్దు", "రద్దు చేయకండి", "క్యాన్సల్ చెయ్యొద్దు"
    r"(?:రద్దు|క్యాన్సిల్|క్యాన్సల్)\s*"
    r"(?:వద్దు|చేయవద్దు|చేయొద్దు|చెయ్యవద్దు|చెయ్యొద్దు|చేయకండి|చెయ్యకండి|చేయకు|చెయ్యకు)",
    # Romanized Telugu: "cancel cheyyoddu", "raddu cheyakandi", "cancel vaddu"
    r"\b(?:cancel|raddu)\s+(?:chey+(?:oddu|avaddu|akandi|aku)|v[ao]ddu)\b",
]


def _has_negated_cancel(text: str) -> bool:
    """Return True when a cancellation word is directly negated."""
    return any(re.search(pattern, text) for pattern in NEGATED_CANCEL_PATTERNS)


def detect_booking_action(message: str) -> BookingAction | None:
    """Detect a booking-management action.

    Individual actions require explicit booking context. The exception is
    an explicit English "cancel" combined with a reschedule action, such
    as "cancel and move it to tomorrow".

    Negated cancellation is ignored, while a separate reschedule request
    can still be detected. A known limitation is that a new-booking
    question containing words such as "when" may be classified as
    "status" when it also mentions booking context.
    """
    text = message.lower().strip().replace("’", "'").replace("‘", "'")

    if not text:
        return None

    has_booking_context = contains_any(text, BOOKING_CONTEXT_KEYWORDS)
    has_cancel = contains_any(text, CANCEL_KEYWORDS)
    has_reschedule = contains_any(text, RESCHEDULE_KEYWORDS)
    has_negated_cancel = _has_negated_cancel(text)

    # Do not count a negated cancellation as a cancellation request.
    if has_negated_cancel:
        has_cancel = False

    # Only the explicit English verb "cancel" permits this exception.
    # Generic "remove/change" combinations are not booking-management intent.
    explicit_cancel = re.search(r"\bcancel\b", text) is not None
    if has_reschedule and (has_booking_context or (has_cancel and explicit_cancel)):
        return "reschedule"

    if not has_booking_context:
        return None

    if has_cancel:
        return "cancel"

    if contains_any(text, STATUS_KEYWORDS):
        return "status"

    return None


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
