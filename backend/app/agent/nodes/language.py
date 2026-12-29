"""Detect the language of a message."""

import logging
import re
from typing import cast

from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.nodes.extract import CITY_KEYWORDS, SERVICE_KEYWORDS, TIME_WORDS
from app.agent.schemas import Language
from app.agent.state import AgentState
from app.llm.router import get_chat_models

logger = logging.getLogger(__name__)

TELUGU_SCRIPT = re.compile(r"[ఀ-౿]")
DEVANAGARI_SCRIPT = re.compile(r"[ऀ-ॿ]")
LOCATION_ONLY_MESSAGES = {
    "hyderabad",
    "vijayawada",
    "guntur",
    "visakhapatnam",
    "vizag",
    "tirupati",
}

KNOWN_SHORT_ANSWERS = (
    {name.lower() for name in CITY_KEYWORDS}
    | {keyword.lower() for keywords in CITY_KEYWORDS.values() for keyword in keywords}
    | {service.replace("_", " ").lower() for service, _ in SERVICE_KEYWORDS}
    | {keyword.lower() for _, keywords in SERVICE_KEYWORDS for keyword in keywords}
    | {word.lower() for word in TIME_WORDS}
    | {value.lower() for value in TIME_WORDS.values()}
)

ROMANIZED_HINDI = {
    "ghar",
    "mein",
    "paani",
    "nahi",
    "bhej",
    "jaldi",
    "kar",
    "do",
    "hai",
    "chahiye",
}

ROMANIZED_TELUGU = {
    "kavali",
    "ledu",
    "pampandi",
    "ventane",
    "intlo",
    "raavatledu",
    "cheyyandi",
}

LANGUAGE_PROMPT = """
Classify the user's message using the project's language-label convention.

Return exactly one label:
- en: English message.
- te: Telugu written in Telugu script.
- hi: Hindi written in Devanagari script.
- mixed: Romanized Telugu, Romanized Hindi, or meaningful code-switching
  between English and another language.

Rules:
1. Telugu written in Telugu script is te.
2. Hindi written in Devanagari script is hi.
3. Telugu written using Latin characters is mixed, even when the
   sentence is entirely Telugu in grammar.
4. Hindi written using Latin characters is mixed, even when the
   sentence is entirely Hindi in grammar.
5. A message combining meaningful English and Telugu/Hindi phrases
   is mixed.
6. English service names, technical terms, borrowed words, and
   location names do not change a native-script Telugu or Hindi
   message into mixed.
7. English-only messages are en.

Examples:
- "Naku plumber kavali" -> mixed
- "Ghar mein paani nahi aa raha" -> mixed
- "Tirupati mein mere ghar ka lakdi ka darwaza toot gaya hai" -> mixed
- "Maa intlo AC pani cheyyatledu" -> mixed
- "మా ఇంట్లో AC పనిచేయడం లేదు" -> te
- "हैदराबाद में मेरी washing machine खराब है" -> hi
- "Please send a plumber to my house" -> en
- "Naku plumber kavali, please send someone today" -> mixed

Return only the label. Do not explain your answer.
"""


def detect_language(text: str) -> Language:
    """Detect language using script and romanized keyword heuristics."""
    if TELUGU_SCRIPT.search(text):
        return "te"

    if DEVANAGARI_SCRIPT.search(text):
        return "hi"

    words = set(re.findall(r"[a-z]+", text.lower()))

    if len(words & ROMANIZED_HINDI) >= 2:
        return "mixed"

    if len(words & ROMANIZED_TELUGU) >= 1:
        return "mixed"

    return "en"


def normalize_short_answer(message: str) -> str:
    """Normalize surrounding whitespace and punctuation in a short answer."""
    return message.strip().strip(".,!?;:").strip().lower()


def is_short_answer(message: str) -> bool:
    """Return True for a short Latin-script answer."""
    normalized = normalize_short_answer(message)

    if not normalized or len(normalized.split()) > 4:
        return False

    return bool(re.fullmatch(r"[a-z0-9\s&-]+", normalized))


def is_known_short_answer(message: str) -> bool:
    """Return whether a short answer matches a known city, service, or time."""
    return normalize_short_answer(message) in KNOWN_SHORT_ANSWERS


def llm_detect_language(text: str) -> Language | None:
    """Detect language using configured fast chat models.

    Return None when models are unavailable or detection fails.
    """
    try:
        models = get_chat_models("fast")
    except Exception:
        logger.exception("Could not initialize language detection models")
        return None

    if not models:
        return None

    messages = [
        SystemMessage(content=LANGUAGE_PROMPT),
        HumanMessage(content=text),
    ]

    for model in models:
        try:
            response = model.invoke(messages)
            answer = response.content

            # Gemini may return content as a list of text blocks.
            if isinstance(answer, list):
                answer = "".join(
                    block["text"]
                    for block in answer
                    if isinstance(block, dict)
                    and block.get("type") == "text"
                    and isinstance(block.get("text"), str)
                )

            if isinstance(answer, str):
                answer = answer.strip().lower().strip("\"'`")
                answer = answer.rstrip(".").strip()

                if answer in {"en", "te", "hi", "mixed"}:
                    return cast(Language, answer)

        except Exception:
            logger.exception(
                "LLM language detection failed with %s",
                type(model).__name__,
            )

    return None


def detect_language_node(state: AgentState) -> AgentState:
    """Detect language while preserving it for ambiguous location-only turns."""
    text = state["message"]

    if TELUGU_SCRIPT.search(text) or DEVANAGARI_SCRIPT.search(text):
        return {"language": detect_language(text)}

    previous_language = state.get("language")
    normalized_text = text.strip().lower().strip(".,!? ")

    if previous_language in {"te", "hi"} and is_short_answer(text) and is_known_short_answer(text):
        return {"language": previous_language}

    if previous_language is not None and normalized_text in LOCATION_ONLY_MESSAGES:
        return {"language": previous_language}

    language = llm_detect_language(text)

    return {"language": language or detect_language(text)}


def rule_based_detect_language_node(state: AgentState) -> AgentState:
    """Detect language using rules only, without making LLM calls."""
    text = state["message"]
    previous_language = state.get("language")
    normalized_text = text.strip().lower().strip(".,!? ")

    if previous_language is not None and normalized_text in LOCATION_ONLY_MESSAGES:
        return {"language": previous_language}

    return {"language": detect_language(text)}
