"""Question selection helpers for the clarification flow."""

from typing import Literal

from app.agent.schemas import Language, ServiceRequest

ClarifyField = Literal["service", "location", "time_window"]

CLARIFY_QUESTIONS: dict[ClarifyField, dict[Language, str]] = {
    "service": {
        "en": "What service do you need?",
        "te": "మీకు ఏ సేవ కావాలి?",
        "hi": "आपको कौन-सी सेवा चाहिए?",
    },
    "location": {
        "en": "Which city do you need the service in?",
        "te": "మీకు ఏ నగరంలో సేవ కావాలి?",
        "hi": "आपको किस शहर में सेवा चाहिए?",
    },
    "time_window": {
        "en": "When would you like the service?",
        "te": "మీకు ఎప్పుడు సేవ కావాలి?",
        "hi": "आपको सेवा कब चाहिए?",
    },
}


def missing_fields(request: ServiceRequest) -> list[ClarifyField]:
    """Return missing clarification fields in the required order."""
    missing: list[ClarifyField] = []

    if not request.service or request.service == "unknown":
        missing.append("service")

    # Provider search requires a city, even when an area is available.
    if not request.city:
        missing.append("location")

    if not request.time_window:
        missing.append("time_window")

    return missing


def clarify_question(field: ClarifyField, language: Language) -> str:
    """Return a short clarification question for a field and language."""
    questions = CLARIFY_QUESTIONS.get(field)

    if questions is None:
        raise ValueError(f"Unsupported clarification field: {field}")

    # Mixed-language conversations use English questions.
    return questions.get(language, questions["en"])
