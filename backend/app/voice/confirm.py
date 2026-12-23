"""Detect spoken confirmation answers in English, Telugu and Hindi."""

import unicodedata
from typing import Literal

# English confirmation words.
ENGLISH_YES = frozenset({"yes", "yeah", "yep", "ok", "okay", "sure"})
ENGLISH_NO = frozenset({"no", "nope", "nah"})
ENGLISH_YES_PHRASES = frozenset({"no problem"})

# Telugu confirmation words in Latin and native scripts.
TELUGU_YES = frozenset({"avunu", "sare", "avunandi", "అవును", "సరే", "అవునండి"})
TELUGU_NO = frozenset({"ledu", "vaddu", "లేదు", "వద్దు", "కాదు", "kadu"})
TELUGU_YES_PHRASES = frozenset({"problem ledu", "ప్రాబ్లమ్ లేదు"})

# Hindi confirmation words in Latin and native scripts.
HINDI_YES = frozenset({"haan", "han", "haanji", "हाँ", "हां", "ठीक"})
HINDI_NO = frozenset({"nahi", "nahin", "नहीं", "नही"})
HINDI_YES_PHRASES = frozenset({"theek hai", "haan ji", "हाँ जी", "हां जी"})

YES_WORDS = ENGLISH_YES | TELUGU_YES | HINDI_YES
NO_WORDS = ENGLISH_NO | TELUGU_NO | HINDI_NO

YES_PHRASES = ENGLISH_YES_PHRASES | TELUGU_YES_PHRASES | HINDI_YES_PHRASES

# Uncertainty and negation take precedence over confirmation.
# Some phrases contain no confirmation words themselves but
# must still block confirmation when combined with yes/no words.
AMBIGUOUS_PHRASES = frozenset(
    {
        "not sure",
        "not really sure",
        "not okay",
        "not ok",
        "not yes",
        "not certain",
        "don t know",
        "do not know",
        "पता नहीं",
        "पता नही",
        "pata nahi",
        "pata nahin",
        "తెలియదు",
        "teliyadu",
        "not no problem",
        "not theek hai",
    }
)

# Standalone uncertainty markers.
UNCERTAIN_WORDS = frozenset({"maybe", "perhaps"})


def parse_confirmation(text: str) -> Literal["yes", "no"] | None:
    """Return yes, no, or None for an unclear or conflicting answer."""
    normalized = unicodedata.normalize("NFC", text).casefold()

    # Preserve Unicode letters and combining marks used in native scripts.
    cleaned = "".join(
        char if unicodedata.category(char)[0] in {"L", "M", "N"} else " " for char in normalized
    )

    tokens = cleaned.split()
    normalized_text = f" {' '.join(tokens)} "

    # Do not confirm or reject an uncertain response.
    if UNCERTAIN_WORDS.intersection(tokens):
        return None

    # Uncertain responses must not trigger a booking confirmation.
    if any(f" {phrase} " in normalized_text for phrase in AMBIGUOUS_PHRASES):
        return None

        # Match affirmative phrases without joining unrelated tokens.
    has_yes_phrase = False
    words: set[str] = set()
    phrase_tokens = sorted(
        (phrase.split() for phrase in YES_PHRASES),
        key=len,
        reverse=True,
    )

    index = 0

    while index < len(tokens):
        for phrase in phrase_tokens:
            if tokens[index : index + len(phrase)] == phrase:
                has_yes_phrase = True
                index += len(phrase)
                break
        else:
            words.add(tokens[index])
            index += 1

    has_yes = has_yes_phrase or bool(words & YES_WORDS)
    has_no = bool(words & NO_WORDS)

    if has_yes and not has_no:
        return "yes"

    if has_no and not has_yes:
        return "no"

    return None
