"""Rule-based intent classification for user messages."""

import re

from app.agent.nodes.extract import (
    EMERGENCY_WORDS,
    SERVICE_KEYWORDS,
    contains_any,
)
from app.agent.state import AgentState, Intent

# Additional romanized emergency terms.
ROMANIZED_EMERGENCY_WORDS = [
    "aag",
    "aag lagi",
    "dhua",
    "dhuaan",
    "bijli ka jhatka",
    "current shock",
    "mantalu",
    "manta",
    "pog",
    "gas leak",
    "gas vasana",
]

# Romanized service terms not already covered by SERVICE_KEYWORDS.
ROMANIZED_SERVICE_WORDS = [
    "kavali",
    "kaavali",
    "plumber kavali",
    "electrician kavali",
    "paani tanker",
    "paani chahiye",
    "bijli mistri",
    "ghar ki safai",
    "safai karwani",
    "painter chahiye",
    "carpenter chahiye",
    "marammat",
    "repair karwana",
]

GREETING_WORDS = [
    "hi",
    "hello",
    "hey",
    "good morning",
    "good afternoon",
    "good evening",
    "namaste",
    "namaskaram",
    "namaskaaram",
    "pranam",
    "vanakkam",
    "నమస్కారం",
    "నమస్తే",
    "హలో",
    "హాయ్",
    "नमस्ते",
    "नमस्कार",
    "प्रणाम",
    "हैलो",
]

THANKS_WORDS = [
    "thank",
    "thanks",
    "thank you",
    "thankyou",
    "many thanks",
    "dhanyavad",
    "dhanyavaad",
    "shukriya",
    "bahut shukriya",
    "dhanyavadalu",
    "dhanyavaadalu",
    "ధన్యవాదాలు",
    "కృతజ్ఞతలు",
    "థాంక్స్",
    "धन्यवाद",
    "शुक्रिया",
    "बहुत धन्यवाद",
]

OTHER_WORDS = [
    "weather",
    "temperature",
    "forecast",
    "news",
    "joke",
    "meaning",
    "who are you",
    "what can you do",
    "how are you",
    "వాతావరణం",
    "ఉష్ణోగ్రత",
    "వార్తలు",
    "జోక్",
    "అర్థం",
    "मौसम",
    "तापमान",
    "समाचार",
    "मजाक",
    "मतलब",
    "कैसे हो",
    "खबर",
    "खबरें",
    "mausam",
    "khabar",
    "khabrein",
]


def _matches(text: str, keywords: list[str]) -> bool:
    """Match English keywords as whole words and native words as substrings."""
    for keyword in keywords:
        if keyword.isascii():
            if re.search(
                rf"(?<![a-z]){re.escape(keyword)}(?![a-z])",
                text,
            ):
                return True
        elif keyword in text:
            return True

    return False


def classify_intent(text: str) -> Intent:
    """Classify a message using multilingual keyword rules only."""
    normalized = text.strip().lower()

    if not normalized:
        return "other"

    # Emergency messages always take priority.
    if contains_any(normalized, EMERGENCY_WORDS) or _matches(normalized, ROMANIZED_EMERGENCY_WORDS):
        return "service_request"

    # Exclude ambiguous generic words from service keyword matching.
    ambiguous_service_words = {"current"}

    service_words = [
        keyword
        for _, keywords in SERVICE_KEYWORDS
        for keyword in keywords
        if keyword not in ambiguous_service_words
    ]

    if contains_any(normalized, service_words) or _matches(normalized, ROMANIZED_SERVICE_WORDS):
        return "service_request"

    # Handle general questions before the standalone current keyword.
    if _matches(normalized, OTHER_WORDS):
        return "other"

    # Standalone electrical-current requests remain service requests.
    if contains_any(normalized, ["current"]):
        return "service_request"

    if _matches(normalized, THANKS_WORDS):
        return "thanks"

    if _matches(normalized, GREETING_WORDS):
        return "greeting"

    # Unknown messages remain service requests by default.
    return "service_request"


def classify_intent_node(state: AgentState) -> AgentState:
    """Set the user's intent in the agent state."""
    return {"intent": classify_intent(state.get("message", ""))}
