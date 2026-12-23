"""Compose the reply in the user's language.

Greetings and thanks use short localized templates.
Service requests receive the usual clarification or confirmation response.
"""

from app.agent.nodes.clarify import clarify_question, missing_fields
from app.agent.schemas import Language, ServiceRequest
from app.agent.state import AgentState

TEMPLATES: dict[str, dict[str, str]] = {
    "en": {
        "ok": "Got it. Looking for a {service} in {city} ({urgency}).",
        "greeting": "Hello! How can I help you today?",
        "thanks": "You're welcome! Let me know if you need a home service.",
    },
    "te": {
        "ok": "సరే, {city}లో {service} కోసం వెతుకుతున్నాను ({urgency}).",
        "greeting": "నమస్కారం! ఈరోజు మీకు ఎలా సహాయం చేయగలను?",
        "thanks": "స్వాగతం! మీకు ఏదైనా గృహ సేవ అవసరమైతే చెప్పండి.",
    },
    "hi": {
        "ok": "ठीक है, {city} में {service} ढूंढ रहे हैं ({urgency})।",
        "greeting": "नमस्ते! आज मैं आपकी कैसे मदद कर सकता हूँ?",
        "thanks": "आपका स्वागत है! अगर आपको किसी घरेलू सेवा की ज़रूरत हो, तो बताइए।",
    },
}

SAFETY_HEADERS = {
    "en": "Safety first:",
    "te": "ముందుగా భద్రత:",
    "hi": "सबसे पहले सुरक्षा:",
}


def _templates_for(language: Language) -> dict[str, str]:
    # Mixed (romanized) messages get English replies for now.
    return TEMPLATES.get(language, TEMPLATES["en"])


def respond_node(state: AgentState) -> AgentState:
    language = state.get("language") or "en"
    templates = _templates_for(language)

    intent = state.get("intent")
    if intent in ("greeting", "thanks"):
        return {"reply": templates[intent]}

    request = state.get("request") or ServiceRequest()

    # Ask about the first missing field using the shared localized questions.
    fields = missing_fields(request)
    if fields:
        reply = clarify_question(fields[0], language)
    else:
        reply = templates["ok"].format(
            service=request.service.replace("_", " "),
            city=request.city,
            urgency=request.urgency,
        )

    # Safety instructions must appear before any clarification question.
    steps = state.get("safety_steps") or []
    if steps:
        header = SAFETY_HEADERS.get(language, SAFETY_HEADERS["en"])
        reply = "\n".join([header, *[f"- {step}" for step in steps], "", reply])

    return {"reply": reply}
