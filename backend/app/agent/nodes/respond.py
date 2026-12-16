"""Compose the reply in the user's language.

Greetings and thanks use short localized templates.
Service requests receive the usual clarification or confirmation response.
"""

from app.agent.schemas import Language, ServiceRequest
from app.agent.state import AgentState

TEMPLATES: dict[str, dict[str, str]] = {
    "en": {
        "ask_service": "What service do you need? For example plumber, electrician or tanker.",
        "ask_city": "Which city and area are you in?",
        "ok": "Got it. Looking for a {service} in {city} ({urgency}).",
        "greeting": "Hello! How can I help you today?",
        "thanks": "You're welcome! Let me know if you need a home service.",
    },
    "te": {
        "ask_service": "మీకు ఏ సర్వీస్ కావాలి? ఉదాహరణకు ప్లంబర్, ఎలక్ట్రీషియన్ లేదా వాటర్ ట్యాంకర్.",
        "ask_city": "మీరు ఏ ఊరు, ఏ ఏరియాలో ఉన్నారు?",
        "ok": "సరే, {city}లో {service} కోసం వెతుకుతున్నాను ({urgency}).",
        "greeting": "నమస్కారం! ఈరోజు మీకు ఎలా సహాయం చేయగలను?",
        "thanks": "స్వాగతం! మీకు ఏదైనా గృహ సేవ అవసరమైతే చెప్పండి.",
    },
    "hi": {
        "ask_service": "आपको कौन सी सर्विस चाहिए? जैसे प्लंबर, इलेक्ट्रीशियन या पानी का टैंकर।",
        "ask_city": "आप किस शहर और इलाके में हैं?",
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
    missing = request.missing_fields()

    if "service" in missing:
        reply = templates["ask_service"]
    elif "city" in missing:
        reply = templates["ask_city"]
    else:
        reply = templates["ok"].format(
            service=request.service.replace("_", " "),
            city=request.city,
            urgency=request.urgency,
        )

    steps = state.get("safety_steps") or []
    if steps:
        header = SAFETY_HEADERS.get(language, SAFETY_HEADERS["en"])
        reply = "\n".join([header, *[f"- {s}" for s in steps], "", reply])
    return {"reply": reply}
