"""Question selection helpers for the clarification flow."""

from app.agent.schemas import Language, ServiceRequest

ClarifyField = str

CLARIFY_QUESTIONS: dict[str, dict[Language, str]] = {
    "service": {
        "en": "What service do you need?",
        "te": "మీకు ఏ సేవ కావాలి?",
        "hi": "आपको कौन-सी सेवा चाहिए?",
        "mixed": "What service do you need?",
    },
    "location": {
        "en": "Which area or location do you need the service in?",
        "te": "మీకు ఏ ప్రాంతంలో సేవ కావాలి?",
        "hi": "आपको किस इलाके में सेवा चाहिए?",
        "mixed": "Which area or location do you need the service in?",
    },
    "time_window": {
        "en": "When would you like the service?",
        "te": "మీకు ఎప్పుడు సేవ కావాలి?",
        "hi": "आपको सेवा कब चाहिए?",
        "mixed": "When would you like the service?",
    },
}


def missing_fields(request: ServiceRequest) -> list[str]:
    """Return missing clarification fields in the required order."""
    missing: list[str] = []

    if not request.service or request.service == "unknown":
        missing.append("service")

    # The existing schema represents location using city and area.
    if not request.city and not request.area:
        missing.append("location")

    if not request.time_window:
        missing.append("time_window")

    return missing


def clarify_question(field: str, language: Language) -> str:
    """Return a short clarification question for a field and language."""
    questions = CLARIFY_QUESTIONS.get(field)

    if questions is None:
        raise ValueError(f"Unsupported clarification field: {field}")

    return questions.get(language, questions["en"])
