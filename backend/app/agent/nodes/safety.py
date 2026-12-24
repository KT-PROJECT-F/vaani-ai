"""Return safety steps before anything else when a request sounds dangerous."""

from app.agent.nodes.extract import contains_any
from app.agent.state import AgentState

HAZARDS: dict[str, tuple[list[str], dict[str, list[str]]]] = {
    "gas": (
        ["gas", "గ్యాస్", "गैस"],
        {
            "en": [
                "Do not use switches, flames or a phone inside.",
                "Get everyone out immediately.",
                "Close the gas regulator and open doors only if it is safe to do so while leaving.",
                (
                    "Call 1906 (LPG emergency) from outside. "
                    "Do not go back inside until it is declared safe."
                ),
            ],
            "te": [
                "ఇంటి లోపల స్విచ్‌లు, మంటలు లేదా ఫోన్ ఉపయోగించవద్దు.",
                "అందరినీ వెంటనే ఇంటి నుండి బయటకు తీసుకెళ్లండి.",
                "బయటకు వెళ్లే మార్గంలో సురక్షితంగా ఉంటే మాత్రమే గ్యాస్ రెగ్యులేటర్‌ను మూసి, తలుపులు తెరవండి.",
                (
                    "బయటకు వెళ్లిన తర్వాత 1906 (LPG అత్యవసర సేవ)కు కాల్ చేయండి. "
                    "సురక్షితమని ప్రకటించే వరకు తిరిగి లోపలికి వెళ్లవద్దు."
                ),
            ],
            "hi": [
                "घर के अंदर स्विच, आग या फोन का इस्तेमाल न करें।",
                "सभी लोगों को तुरंत घर से बाहर निकालें।",
                "बाहर निकलते समय केवल सुरक्षित होने पर ही गैस रेगुलेटर बंद करें और दरवाजे खोलें।",
                (
                    "बाहर पहुंचकर 1906 (LPG आपातकालीन सेवा) पर कॉल करें। "
                    "सुरक्षित घोषित होने तक वापस अंदर न जाएं।"
                ),
            ],
        },
    ),
    "electric": (
        [
            "spark",
            "shock",
            "smoke",
            "fire",
            "షాక్",
            "నిప్పురవ్వలు",
            "పొగ",
            "మంట",
            "చిచ్చు",
            "चिंगारी",
            "झटका",
            "धुआँ",
            "आग",
            "लपट",
        ],
        {
            "en": [
                (
                    "If there is fire or heavy smoke, get everyone out "
                    "and call 101 (fire service) from outside."
                ),
                "Do not touch wires or switches with wet hands.",
                "Keep children away from the area.",
                "Switch off the main power supply only if it is safe to do so.",
            ],
            "te": [
                "మంటలు లేదా దట్టమైన పొగ ఉంటే, అందరినీ బయటకు తీసుకెళ్లి బయట నుండి 101 (అగ్నిమాపక సేవ)కు కాల్ చేయండి.",
                "తడి చేతులతో వైర్లు లేదా స్విచ్‌లను తాకవద్దు.",
                "పిల్లలను ఆ ప్రాంతానికి దూరంగా ఉంచండి.",
                "సురక్షితంగా ఉంటే మాత్రమే ప్రధాన విద్యుత్ సరఫరాను ఆపివేయండి.",
            ],
            "hi": [
                "आग या घना धुआं होने पर सभी को बाहर निकालें और बाहर से 101 (अग्निशमन सेवा) पर कॉल करें।",
                "गीले हाथों से तारों या स्विच को न छुएं।",
                "बच्चों को उस जगह से दूर रखें।",
                "मुख्य बिजली की सप्लाई केवल तभी बंद करें जब ऐसा करना सुरक्षित हो।",
            ],
        },
    ),
}


def safety_check_node(state: AgentState) -> AgentState:
    lowered = state["message"].lower()
    language = state.get("language") or "en"
    steps: list[str] = []

    for words, translations in HAZARDS.values():
        if contains_any(lowered, words):
            hazard_steps = translations.get(language, translations["en"])
            steps.extend(hazard_steps)

    if not steps:
        return {"safety_steps": []}

    request = state["request"].model_copy(update={"urgency": "emergency"})
    return {"safety_steps": steps, "request": request}
