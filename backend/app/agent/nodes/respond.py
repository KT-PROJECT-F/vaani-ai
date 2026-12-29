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
        "found_intro": "Search results for {service} in {city} ({urgency}):",
        "not_found_intro": "I searched for a {service} in {city} ({urgency}).",
        "greeting": "Hello! How can I help you today?",
        "thanks": "You're welcome! Let me know if you need a home service.",
        "providers": "Matching providers:",
        "no_providers": ("Sorry, no matching providers were found. Please try another city."),
        "provider": (
            "{index}. {name} — {area} | Rating: {rating}/5 | Price: ₹{price_min}–₹{price_max}"
        ),
    },
    "te": {
        "ok": "సరే, {city}లో {service} కోసం వెతుకుతున్నాను ({urgency}).",
        "found_intro": ("{city}లో {service} కోసం ({urgency}) శోధన ఫలితాలు:"),
        "not_found_intro": ("{city}లో {service} కోసం ({urgency}) వెతికాను."),
        "greeting": "నమస్కారం! ఈరోజు మీకు ఎలా సహాయం చేయగలను?",
        "thanks": "స్వాగతం! మీకు ఏదైనా గృహ సేవ అవసరమైతే చెప్పండి.",
        "providers": "మీ అవసరానికి సరిపోలే సర్వీస్ ప్రొవైడర్లు:",
        "no_providers": ("క్షమించండి, సరిపోలే సర్వీస్ ప్రొవైడర్లు కనుగొనబడలేదు. దయచేసి మరో నగరాన్ని ప్రయత్నించండి."),
        "provider": ("{index}. {name} — {area} | రేటింగ్: {rating}/5 | ధర: ₹{price_min}–₹{price_max}"),
    },
    "hi": {
        "ok": "ठीक है, {city} में {service} ढूंढ रहे हैं ({urgency})।",
        "found_intro": ("{city} में {service} के लिए ({urgency}) खोज के परिणाम:"),
        "not_found_intro": ("मैंने {city} में {service} के लिए ({urgency}) खोज की।"),
        "greeting": "नमस्ते! आज मैं आपकी कैसे मदद कर सकता हूँ?",
        "thanks": "आपका स्वागत है! अगर आपको किसी घरेलू सेवा की ज़रूरत हो, तो बताइए।",
        "providers": "आपकी ज़रूरत से मेल खाने वाले सर्विस प्रोवाइडर:",
        "no_providers": (
            "क्षमा करें, कोई उपयुक्त सर्विस प्रोवाइडर नहीं मिला। कृपया किसी दूसरे शहर में प्रयास करें।"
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

    request = state.get("request") or ServiceRequest()

    # Ask about the first missing field using the shared localized questions.
    fields = missing_fields(request)
    if fields:
        reply = clarify_question(fields[0], language)
    else:
        service = request.service.replace("_", " ")
        search_status = state.get("provider_search_status")

        if search_status == "found":
            providers = state.get("providers") or []
            if providers:
                intro = templates["found_intro"].format(
                    service=service,
                    city=request.city,
                    urgency=request.urgency,
                )
                reply = "\n\n".join([intro, _format_providers(providers, templates)])
            else:
                reply = templates["ok"].format(
                    service=service,
                    city=request.city,
                    urgency=request.urgency,
                )
        elif search_status == "not_found":
            intro = templates["not_found_intro"].format(
                service=service,
                city=request.city,
                urgency=request.urgency,
            )
            reply = "\n\n".join([intro, templates["no_providers"]])
        else:
            # Preserve a normal confirmation when search has not run or failed.
            reply = templates["ok"].format(
                service=service,
                city=request.city,
                urgency=request.urgency,
            )

    # Safety instructions must appear before the rest of the reply.
    steps = state.get("safety_steps") or []
    if steps:
        header = SAFETY_HEADERS.get(language, SAFETY_HEADERS["en"])
        reply = "\n".join([header, *[f"- {step}" for step in steps], "", reply])

    return {"reply": reply}
