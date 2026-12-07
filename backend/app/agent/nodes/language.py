
"""Detect the language of a message."""

import logging
import re
from typing import cast

from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.schemas import Language
from app.agent.state import AgentState
from app.llm.router import get_chat_models

logger = logging.getLogger(__name__)

TELUGU_SCRIPT = re.compile(r"[ఀ-౿]")
DEVANAGARI_SCRIPT = re.compile(r"[ऀ-ॿ]")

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
Identify the language of the user's entire message.

Return exactly one label:
- en: English-dominant message.
- te: Telugu-dominant message, including Telugu written in Latin script.
- hi: Hindi-dominant message, including Hindi written in Latin script.
- mixed: Genuine code-switching between two or more languages.

Important rules:
1. Identify the language from sentence structure and grammar,
   not merely from service names or borrowed English words.
2. A Telugu sentence containing words like plumber, carpenter,
   washing machine, or water tanker is still te if its grammar
   and overall language are Telugu.
3. A Hindi sentence containing English service terms is still hi
   if its grammar and overall language are Hindi.
4. Use mixed when meaningful phrases or clauses from different
   languages are combined, rather than just isolated borrowed terms.
5. Do not classify a message as Telugu merely because it mentions
   an Indian city or service.
6. Do not classify a message as mixed merely because it contains
   an English loanword.
7. English service names, technical terms, location names,
   and isolated English words inside Telugu or Hindi grammar
   do not make a message mixed.
8. If the sentence structure and grammar are Telugu, classify it
   as te even when it contains English phrases such as
   "full house cleaning", "pest control service", or "afternoon slot".
9. If the sentence structure and grammar are Hindi, classify it
   as hi even when it contains English service terms.
10. Use mixed when there is a meaningful switch in sentence
    structure or a complete clause in another language.

Examples:
- "Naku plumber kavali" -> te
- "Ghar mein paani nahi aa raha" -> hi
- "Naku plumber kavali, please send someone today" -> mixed
- "Please send a plumber to my house" -> en
- "Maa intlo AC pani cheyyatledu" -> te
- "Meri washing machine kharab hai" -> hi
- "Hyderabad lo kitchen lo cockroaches ekkuva unnayi, pest control service today kavali" -> te
- "Naku plumber kavali, please send someone today" -> mixed

Return only the label. Do not explain your answer.
"""

LANGUAGE_PROVIDER_TIMEOUT_SECONDS = 3.0


def detect_language(text: str) -> Language:
    """Detect language using script and romanized keyword heuristics."""
    if TELUGU_SCRIPT.search(text):
        return "te"

    if DEVANAGARI_SCRIPT.search(text):
        return "hi"

    words = set(re.findall(r"[a-z]+", text.lower()))

    if len(words & ROMANIZED_HINDI) >= 2:
        return "hi"

    if len(words & ROMANIZED_TELUGU) >= 1:
        return "te"

    return "en"


def llm_detect_language(text: str) -> Language | None:
    """Detect language using configured fast chat models.

    Return None when models are unavailable or detection fails.
    """
    try:
        models = get_chat_models(
            "fast",
            timeout=LANGUAGE_PROVIDER_TIMEOUT_SECONDS,
        )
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
    """Use LLM detection for romanized text and rules for native scripts."""
    text = state["message"]

    # Native scripts are reliable; avoid unnecessary LLM calls.
    if TELUGU_SCRIPT.search(text) or DEVANAGARI_SCRIPT.search(text):
        return {"language": detect_language(text)}

    language = llm_detect_language(text)

    return {"language": language or detect_language(text)}
