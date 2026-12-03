"""Extract a structured ServiceRequest from the user's message.

Uses the LLM extractor when API keys are set, otherwise a multilingual
rule-based extractor so the app works without API keys.
"""

import logging
import re
from collections.abc import Callable

from app.agent.schemas import ServiceRequest, ServiceType, Urgency
from app.agent.state import AgentState

logger = logging.getLogger(__name__)

Extractor = Callable[[str], ServiceRequest]

# More specific service patterns should appear before broader patterns.
SERVICE_KEYWORDS: list[tuple[ServiceType, list[str]]] = [
    (
        "water_tanker",
        [
            "water tanker",
            "tanker",
            "paani nahi",
            "water not coming",
            "no water supply",
            "నీటి ట్యాంకర్",
            "వాటర్ ట్యాంకర్",
            "ట్యాంకర్",
            "पानी का टैंकर",
            "पानी नहीं",
            "वॉटर टैंकर",
        ],
    ),
    (
        "electrician",
        [
            "electrician",
            "electrical",
            "fuse",
            "current",
            "power cut",
            "switch",
            "wiring",
            "bijli",
            "కరెంట్",
            "ఎలక్ట్రీషియన్",
            "बिजली",
            "इलेक्ट्रीशियन",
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
            "నల",
            "प्लंबर",
            "नल",
            "पाइप",
        ],
    ),
    (
        "ac_repair",
        [
            "air conditioner",
            "not cooling",
            "ac",
            "ఏసీ",
            "एसी",
            "ठंडा नहीं",
        ],
    ),
    (
        "carpenter",
        [
            "carpenter",
            "door",
            "furniture",
            "wood",
            "wooden cupboard",
            "लकड़ी का दरवाजा",
            "बढ़ई",
        ],
    ),
    (
        "house_cleaning",
        [
            "house cleaning",
            "deep clean",
            "cleaning",
            "maid",
            "घर की सफाई",
            "हाउस क्लीनिंग",
        ],
    ),
    (
        "pest_control",
        [
            "pest control",
            "pest",
            "cockroach",
            "cockroaches",
            "termite",
            "termites",
            "rats",
            "mosquito",
            "कॉकरोच",
            "पेस्ट कंट्रोल",
            "दीमक",
        ],
    ),
    (
        "appliance_repair",
        [
            "washing machine",
            "fridge",
            "refrigerator",
            "microwave",
            "appliance repair",
        ],
    ),
    (
        "ro_service",
        [
            "ro purifier",
            "ro water purifier",
            "purifier",
            "water filter",
            "ro వాటర్ ప్యూరిఫైయర్",
            "వాటర్ ప్యూరిఫైయర్",
            "ప్యూరిఫైయర్",
        ],
    ),
    (
        "painter",
        [
            "painter",
            "painting",
            "paint",
            "wall colour",
            "wall color",
            "दीवारों पर पेंट",
        ],
    ),
]

CITY_KEYWORDS: dict[str, list[str]] = {
    "Hyderabad": ["hyderabad", "హైదరాబాద్", "हैदराबाद"],
    "Vijayawada": ["vijayawada", "bezawada", "విజయవాడ", "विजयवाड़ा"],
    "Guntur": ["guntur", "గుంటూరు", "गुंटूर"],
    "Visakhapatnam": [
        "visakhapatnam",
        "vizag",
        "విశాఖపట్నం",
        "విశాఖ",
        "विशाखापत्तनम",
    ],
    "Tirupati": ["tirupati", "తిరుపతి", "तिरुपति"],
}

EMERGENCY_WORDS = [
    "gas",
    "spark",
    "sparks",
    "shock",
    "fire",
    "smoke",
    "flood",
    "గ్యాస్",
    "షాక్",
    "మంట",
]

TODAY_WORDS = [
    "urgent",
    "urgently",
    "today",
    "now",
    "asap",
    "jaldi",
    "aaj",
    "tonight",
    "this evening",
    "ventane",
    "ఈరోజే",
    "ఈరోజు",
    "ఇప్పుడే",
    "వెంటనే",
    "अभी",
    "आज",
    "जल्दी",
]

TIME_WORDS: dict[str, str] = {
    "morning": "morning",
    "ఉదయం": "morning",
    "सुबह": "morning",
    "afternoon": "afternoon",
    "మధ్యాహ్నం": "afternoon",
    "दोपहर": "afternoon",
    "evening": "evening",
    "సాయంత్రం": "evening",
    "शाम": "evening",
    "tonight": "evening",
    "now": "now",
    "ఇప్పుడే": "now",
    "వెంటనే": "now",
    "अभी": "now",
    "वर्तमान में": "now",
}

INDIC_TOKEN = r"[\w\u0900-\u097F\u0C00-\u0C7F]+"

AREA_MARKER_PATTERN = re.compile(
    rf"(?P<area>{INDIC_TOKEN}(?:[\s-]+{INDIC_TOKEN}){{0,3}})\s+"
    r"(?:daggara|area(?:\s+ki)?|దగ్గర(?:కు)?|ప్రాంతంలో|ప్రాంతం|"
    r"के पास|में)",
    re.IGNORECASE,
)


def contains(text: str, word: str) -> bool:
    """Match English words safely and Indic words as substrings.

    English matching supports common endings, while avoiding false matches
    such as 'ac' inside 'account' or 'now' inside 'know'.
    """
    if word.isascii():
        return (
            re.search(
                rf"\b{re.escape(word)}(s|es|ing|ed)?\b",
                text,
            )
            is not None
        )
    return word in text


def contains_any(text: str, words: list[str]) -> bool:
    return any(contains(text, word) for word in words)


def _clean_area(value: str) -> str | None:
    """Clean a captured locality without translating its original spelling."""
    area = value.strip(" \t\r\n.,;:()[]{}")

    # Remove a leading location word.
    parts = area.split(maxsplit=1)
    if parts and parts[0].casefold() in {"में", "లో", "లోని", "lo"}:
        area = parts[1] if len(parts) > 1 else ""

    # Remove a city name and its attached or separated location suffix.
    for aliases in CITY_KEYWORDS.values():
        for alias in aliases:
            area = re.sub(
                rf"^{re.escape(alias)}(?:లోని|లో|కి|కు|में)?"
                rf"(?:\s+lo)?\s+",
                "",
                area,
                flags=re.IGNORECASE,
            )

    # Remove a location word exposed after removing the city name.
    parts = area.split(maxsplit=1)
    if parts and parts[0].casefold() in {"में", "లో", "లోని", "lo"}:
        area = parts[1] if len(parts) > 1 else ""

    area = area.strip(" \t\r\n.,;:()[]{}")
    if not area:
        return None

    lowered = area.casefold()

    for city, aliases in CITY_KEYWORDS.items():
        if lowered == city.casefold() or any(lowered == alias.casefold() for alias in aliases):
            return None

    # Reject sentence fragments rather than treating them as localities.
    if any(mark in area for mark in (".", "!", "?", "।", ",")):
        return None

    return area


def extract_area(text: str) -> str | None:
    """Extract a locality appearing before a common location marker."""

    # Prefer an English locality explicitly written in parentheses.
    parenthesized = re.search(
        r"\(([A-Za-z][A-Za-z0-9]*(?:\s+[A-Za-z][A-Za-z0-9]*){0,3})\)"
        r"\s*దగ్గర(?:కు)?",
        text,
    )
    if parenthesized:
        return parenthesized.group(1).strip()

    # Handle comma-separated forms such as:
    # "Madhapur, Hyderabad."
    # "Madhapur, Hyderabad lo"
    for aliases in CITY_KEYWORDS.values():
        for alias in aliases:
            city_match = re.search(
                rf"(?<!\w){re.escape(alias)}(?=\s|[.,!?]|$)",
                text,
                re.IGNORECASE,
            )
            if city_match is None:
                continue

            prefix = text[: city_match.start()]
            if "," not in prefix:
                continue

            candidate = prefix.rstrip(" ,").rsplit(",", 1)[-1].strip(" ,.")
            area = _clean_area(candidate)

            if area:
                return area

    # Check locality markers, including Hindi "में" and Telugu "లో".
    matches = list(AREA_MARKER_PATTERN.finditer(text))

    for match in reversed(matches):
        area = _clean_area(match.group("area"))
        if area:
            return area

    return None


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
        (value for word, value in TIME_WORDS.items() if contains(lowered, word)),
        None,
    )

    return ServiceRequest(
        service=service,
        problem=text.strip()[:200],
        urgency=urgency,
        city=city,
        area=extract_area(text),
        time_window=time_window,
    )


def extract_details_node(
    state: AgentState,
    extractor: Extractor | None,
) -> AgentState:
    text = state["message"]
    if extractor is not None:
        try:
            return {"request": extractor(text)}
        except Exception:
            logger.exception("LLM extraction failed, using rule-based extractor")
    return {"request": rule_based_extract(text)}
