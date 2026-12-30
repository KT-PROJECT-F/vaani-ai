"""Extract a structured ServiceRequest from the user's message.

Uses the LLM extractor when API keys are set, otherwise a rule-based extractor so the
app works on day 1 without any keys.
"""

import logging
import re
from collections.abc import Callable

from app.agent.schemas import ServiceRequest, ServiceType, Urgency
from app.agent.state import AgentState

logger = logging.getLogger(__name__)

Extractor = Callable[[str], ServiceRequest]

# Order matters: more specific services first.
SERVICE_KEYWORDS: list[tuple[ServiceType, list[str]]] = [
    (
        "water_tanker",
        [
            "tanker",
            "paani nahi",
            "water not coming",
            "ట్యాంకర్",
            "నీటి ట్యాంకర్",
            "पानी का टैंकर",
        ],
    ),
    (
        "electrician",
        [
            "electrician",
            "fuse",
            "current",
            "power cut",
            "switch",
            "wiring",
            "bijli",
            "కరెంట్",
            "ఎలక్ట్రీషియన్",
            "बिजली",
            "बिजली मिस्त्री",
        ],
    ),
    (
        "plumber",
        [
            "plumber",
            "leak",
            "sink",
            "tap",
            "pipe",
            "drain",
            "ప్లంబర్",
            "కుళాయి",
            "ట్యాప్",
            "प्लंबर",
            "नल",
            "नलसाज",
        ],
    ),
    (
        "ac_repair",
        [
            "ac",
            "air conditioner",
            "not cooling",
            "ఏసీ",
            "ఏసీ మరమ్మత్తు",
            "एसी",
            "एसी मरम्मत",
        ],
    ),
    (
        "carpenter",
        [
            "carpenter",
            "door",
            "furniture",
            "wood",
            "వడ్రంగి",
            "बढ़ई",
        ],
    ),
    (
        "house_cleaning",
        [
            "cleaning",
            "deep clean",
            "maid",
            "ఇంటి శుభ్రత",
            "ఇల్లు శుభ్రం",
            "ఇంటి క్లీనింగ్",
            "घर की सफाई",
            "साफ-सफाई",
            "झाड़ू पोछा",
        ],
    ),
    (
        "pest_control",
        [
            "pest",
            "cockroach",
            "termite",
            "rats",
            "mosquito",
            "కీటక నియంత్రణ",
            "బొద్దింకలు",
            "దోమలు",
            "ఎలుకలు",
            "పెస్ట్ కంట్రోల్",
            "कीट नियंत्रण",
            "कॉकरोच",
            "मच्छर",
            "चूहे",
            "पेस्ट कंट्रोल",
        ],
    ),
    (
        "appliance_repair",
        [
            "washing machine",
            "fridge",
            "refrigerator",
            "microwave",
            "గృహోపకరణాల మరమ్మత్తు",
            "వాషింగ్ మెషిన్",
            "ఫ్రిజ్",
            "మైక్రోవేవ్",
            "घरेलू उपकरण मरम्मत",
            "वॉशिंग मशीन",
            "फ्रिज",
            "माइक्रोवेव",
        ],
    ),
    (
        "ro_service",
        [
            "ro",
            "purifier",
            "water filter",
            "ఆర్వో సేవ",
            "వాటర్ ప్యూరిఫైయర్",
            "వాటర్ ఫిల్టర్",
            "आरओ सेवा",
            "वॉटर प्यूरीफायर",
            "पानी का फिल्टर",
        ],
    ),
    (
        "painter",
        [
            "paint",
            "painter",
            "wall colour",
            "wall color",
            "రంగుల పని",
            "పెయింటర్",
            "గోడలకు రంగులు",
            "रंगाई-पुताई",
            "पेंटर",
            "दीवारों पर पेंट",
            "पेंट करवाना",
        ],
    ),
]


CITY_KEYWORDS: dict[str, list[str]] = {
    "Hyderabad": ["hyderabad", "హైదరాబాద్", "हैदराबाद"],
    "Vijayawada": ["vijayawada", "bezawada", "విజయవాడ", "विजयवाड़ा"],
    "Guntur": ["guntur", "గుంటూరు"],
    "Visakhapatnam": ["visakhapatnam", "vizag", "విశాఖ"],
    "Tirupati": ["tirupati", "తిరుపతి"],
}

EMERGENCY_WORDS = [
    "gas",
    "spark",
    "shock",
    "fire",
    "smoke",
    "flood",
    "గ్యాస్",
    "షాక్",
    "మంట",
    "అగ్ని",
    "పొగ",
    "गैस",
    "आग",
    "धुआँ",
]

TODAY_WORDS = [
    "urgent",
    "today",
    "now",
    "asap",
    "jaldi",
    "tonight",
    "this evening",
    "ventane",
    "ఈరోజే",
    "ఇప్పుడే",
    "अभी",
    "आज",
]

TIME_WORDS = {
    "morning": "morning",
    "afternoon": "afternoon",
    "evening": "evening",
    "tonight": "evening",
    "now": "now",
    "jaldi": "now",
    "ఈరోజే": "today",
    # Telugu
    "ఉదయం": "morning",
    "మధ్యాహ్నం": "afternoon",
    "సాయంత్రం": "evening",
    # Hindi
    "सुबह": "morning",
    "दोपहर": "afternoon",
    "शाम": "evening",
}


def find_matches(text: str, word: str) -> list[tuple[int, int]]:
    """Return matching spans using the shared keyword-matching rules.

    English words match whole words plus simple endings ("leak" matches
    "leaking"). Telugu and Hindi words match as substrings because suffixes
    attach to them.
    """
    lowered = text.lower()
    lowered_word = word.lower()

    if lowered_word.isascii():
        pattern = re.compile(rf"\b{re.escape(lowered_word)}(s|es|ing|ed)?\b")
        return [(match.start(), match.end()) for match in pattern.finditer(lowered)]

    matches: list[tuple[int, int]] = []
    start = 0

    while True:
        position = lowered.find(lowered_word, start)

        if position == -1:
            break

        matches.append((position, position + len(lowered_word)))
        start = position + 1

    return matches


def contains(text: str, word: str) -> bool:
    """Return whether a word matches using the shared matching rules."""
    return bool(find_matches(text, word))


def contains_any(text: str, words: list[str]) -> bool:
    return any(contains(text, word) for word in words)


def rule_based_extract(text: str) -> ServiceRequest:
    lowered = text.lower()
    service: ServiceType = "unknown"

    for candidate, words in SERVICE_KEYWORDS:
        if contains_any(lowered, words):
            service = candidate
            break

    city = next(
        (name for name, words in CITY_KEYWORDS.items() if contains_any(lowered, words)),
        None,
    )

    urgency: Urgency
    if contains_any(lowered, EMERGENCY_WORDS):
        urgency = "emergency"
    elif contains_any(lowered, TODAY_WORDS):
        urgency = "today"
    else:
        urgency = "flexible"

    time_window = next(
        (value for keyword, value in TIME_WORDS.items() if contains(lowered, keyword)),
        None,
    )

    return ServiceRequest(
        service=service,
        problem=text.strip()[:200],
        urgency=urgency,
        city=city,
        time_window=time_window,
    )


def extract_details_node(state: AgentState, extractor: Extractor | None) -> AgentState:
    text = state["message"]

    if extractor is not None:
        try:
            return {"request": extractor(text)}
        except Exception:
            logger.exception("LLM extraction failed, using rule-based extractor")

    return {"request": rule_based_extract(text)}
