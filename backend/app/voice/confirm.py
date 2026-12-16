"""Detect spoken confirmation answers in English, Telugu and Hindi."""

import unicodedata
from typing import Literal

# English confirmation words.
ENGLISH_YES = frozenset({"yes", "yeah", "yep", "ok", "okay", "sure"})
ENGLISH_NO = frozenset({"no", "nope", "nah"})

# Telugu confirmation words in Latin and native scripts.
TELUGU_YES = frozenset({"avunu", "sare", "అవును", "సరే"})
TELUGU_NO = frozenset({"ledu", "vaddu", "లేదు", "వద్దు", "కాదు", "kadu"})

# Hindi confirmation words in Latin and native scripts.
HINDI_YES = frozenset({"haan", "han", "ha", "हाँ", "हां", "ठीक"})
HINDI_NO = frozenset({"nahi", "nahin", "नहीं", "नही", "ना"})

YES_WORDS = ENGLISH_YES | TELUGU_YES | HINDI_YES
NO_WORDS = ENGLISH_NO | TELUGU_NO | HINDI_NO

# Common ambiguous phrases that should not confirm or reject a booking.
AMBIGUOUS_PHRASES = frozenset(
    {
        "not sure",
        "not okay",
        "not ok",
        "not certain",
        "don t know",
        "do not know",
        "पता नहीं",
        "पता नही",
        "pata nahi",
        "pata nahin",
        "తెలియదు",
        "teliyadu",
    }
)


def parse_confirmation(text: str) -> Literal["yes", "no"] | None:
    """Return yes, no, or None for an unclear or conflicting answer."""
    normalized = unicodedata.normalize("NFC", text).casefold()

    # Preserve Unicode letters and combining marks used in native scripts.
    cleaned = "".join(
        char if unicodedata.category(char)[0] in {"L", "M", "N"} else " " for char in normalized
    )

    tokens = cleaned.split()
    normalized_text = " ".join(tokens)

    # Avoid treating uncertainty as explicit confirmation.
    if any(f" {phrase} " in f" {normalized_text} " for phrase in AMBIGUOUS_PHRASES):
        return None

    words = set(tokens)

    has_yes = bool(words & YES_WORDS)
    has_no = bool(words & NO_WORDS)

    if has_yes and not has_no:
        return "yes"

    if has_no and not has_yes:
        return "no"

    return None
