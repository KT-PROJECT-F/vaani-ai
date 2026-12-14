"""Return safety steps before anything else when a request sounds dangerous."""

from app.agent.nodes.extract import contains_any
from app.agent.state import AgentState

HAZARDS: dict[str, tuple[list[str], dict[str, list[str]]]] = {
    "gas": (
        ["gas", "గ్యాస్", "गैस"],
        {
            "en": [
                "Do not switch any lights or appliances on or off.",
                "Turn off the gas cylinder regulator.",
                "Open all doors and windows.",
                "Leave the house and call 1906 (LPG emergency) if the smell is strong.",
            ],
            "te": [
                "లైట్లు లేదా ఎలక్ట్రిక్ పరికరాలను ఆన్ లేదా ఆఫ్ చేయవద్దు.",
                "గ్యాస్ సిలిండర్ రెగ్యులేటర్‌ను మూసివేయండి.",
                "అన్ని తలుపులు మరియు కిటికీలు తెరవండి.",
                "గ్యాస్ వాసన ఎక్కువగా ఉంటే ఇంటి నుండి బయటకు వెళ్లి 1906 (LPG అత్యవసర సేవ)కు కాల్ చేయండి.",
            ],
            "hi": [
                "किसी भी लाइट या बिजली के उपकरण को चालू या बंद न करें।",
                "गैस सिलेंडर का रेगुलेटर बंद कर दें।",
                "सभी दरवाजे और खिड़कियां खोल दें।",
                "गैस की गंध तेज हो तो घर से बाहर निकलें और 1906 (LPG आपातकालीन सेवा) पर कॉल करें।",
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
                "Switch off the main power supply if it is safe to reach.",
                "Do not touch wires or switches with wet hands.",
                "Keep children away from the area.",
                "Call 101 (fire) if there is fire or heavy smoke.",
            ],
            "te": [
                "సురక్షితంగా చేరుకోగలిగితే ప్రధాన విద్యుత్ సరఫరాను ఆపివేయండి.",
                "తడి చేతులతో వైర్లు లేదా స్విచ్‌లను తాకవద్దు.",
                "పిల్లలను ఆ ప్రాంతానికి దూరంగా ఉంచండి.",
                "మంటలు లేదా దట్టమైన పొగ ఉంటే 101 (అగ్నిమాపక సేవ)కు కాల్ చేయండి.",
            ],
            "hi": [
                "यदि सुरक्षित रूप से पहुंच सकें, तो मुख्य बिजली की सप्लाई बंद कर दें।",
                "गीले हाथों से तारों या स्विच को न छुएं।",
                "बच्चों को उस जगह से दूर रखें।",
                "आग या घना धुआं होने पर 101 (अग्निशमन सेवा) पर कॉल करें।",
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
