"""Compose the reply in the user's language.

Greetings and thanks use short localized templates.
Complete service requests include matching provider details when available.
"""

from app.agent.nodes.clarify import clarify_question, missing_fields
from app.agent.schemas import Language, ServiceRequest
from app.agent.state import AgentState, ProviderResult

TEMPLATES: dict[str, dict[str, str]] = {
    "en": {
        "ok": "Got it. Looking for a {service} in {city} ({urgency}).",
        "greeting": "Hello! How can I help you today?",
        "thanks": "You're welcome! Let me know if you need a home service.",
        "providers": "Here are the available providers:",
        "no_providers": "Sorry, no matching providers were found. Please try another area or city.",
        "provider": (
            "{index}. {name} — {area} | Rating: {rating}/5 | Price: ₹{price_min}–₹{price_max}"
        ),
    },
    "te": {
        "ok": "సరే, {city}లో {service} కోసం వెతుకుతున్నాను ({urgency}).",
        "greeting": "నమస్కారం! ఈరోజు మీకు ఎలా సహాయం చేయగలను?",
        "thanks": "స్వాగతం! మీకు ఏదైనా గృహ సేవ అవసరమైతే చెప్పండి.",
        "providers": "మీకు అందుబాటులో ఉన్న సర్వీస్ ప్రొవైడర్లు:",
        "no_providers": "క్షమించండి, సరిపోలే సర్వీస్ ప్రొవైడర్లు కనుగొనబడలేదు. వేరే ప్రాంతం లేదా నగరాన్ని ప్రయత్నించండి.",
        "provider": ("{index}. {name} — {area} | రేటింగ్: {rating}/5 | ధర: ₹{price_min}–₹{price_max}"),
    },
    "hi": {
        "ok": "ठीक है, {city} में {service} ढूंढ रहे हैं ({urgency})।",
        "greeting": "नमस्ते! आज मैं आपकी कैसे मदद कर सकता हूँ?",
        "thanks": "आपका स्वागत है! अगर आपको किसी घरेलू सेवा की ज़रूरत हो, तो बताइए।",
        "providers": "यहाँ उपलब्ध सर्विस प्रोवाइडर हैं:",
        "no_providers": (
            "क्षमा करें, कोई उपयुक्त सर्विस प्रोवाइडर नहीं मिला। कृपया कोई दूसरा क्षेत्र या शहर आज़माएँ।"
        ),
        "provider": (
            "{index}. {name} — {area} | रेटिंग: {rating}/5 | कीमत: ₹{price_min}–₹{price_max}"
        ),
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


def _format_providers(
    providers: list[ProviderResult],
    templates: dict[str, str],
) -> str:
    """Format provider details using localized labels."""
    lines = [
        templates["provider"].format(
            index=index,
            name=provider["name"],
            area=provider["area"],
            rating=provider["rating"],
            price_min=provider["price_min"],
            price_max=provider["price_max"],
        )
        for index, provider in enumerate(providers[:3], start=1)
    ]

    return "\n".join([templates["providers"], *lines])


def respond_node(state: AgentState) -> AgentState:
    language = state.get("language") or "en"
    templates = _templates_for(language)

    intent = state.get("intent")
    if intent in ("greeting", "thanks"):
        return {"reply": templates[intent]}

    request = state.get("request") or ServiceRequest(
        service="unknown",
        problem="",
        urgency="flexible",
        city=None,
        area=None,
        time_window=None,
    )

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

        search_status = state.get("provider_search_status")
        if search_status == "found":
            providers = state.get("providers") or []
            if providers:
                reply = "\n\n".join([reply, _format_providers(providers, templates)])
        elif search_status == "not_found":
            reply = "\n\n".join([reply, templates["no_providers"]])

    # Safety instructions must appear before the rest of the reply.
    steps = state.get("safety_steps") or []
    if steps:
        header = SAFETY_HEADERS.get(language, SAFETY_HEADERS["en"])
        reply = "\n".join([header, *[f"- {step}" for step in steps], "", reply])

    return {"reply": reply}
