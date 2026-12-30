import pytest

from app.agent.nodes.clarify import clarify_question
from app.agent.nodes.respond import SAFETY_HEADERS, TEMPLATES, respond_node
from app.agent.schemas import ServiceRequest
from app.agent.state import ProviderResult


@pytest.mark.parametrize(
    ("language", "expected_header"),
    [
        ("en", "Safety first:"),
        ("te", "ముందుగా భద్రత:"),
        ("hi", "सबसे पहले सुरक्षा:"),
    ],
)
def test_safety_header_matches_language(language: str, expected_header: str) -> None:
    result = respond_node(
        {
            "language": language,
            "request": ServiceRequest(
                service="plumber",
                city="Hyderabad",
                urgency="emergency",
                time_window="today",
            ),
            "safety_steps": ["Follow the safety instructions."],
        }
    )

    assert result["reply"].startswith(expected_header)
    assert "- Follow the safety instructions." in result["reply"]


@pytest.mark.parametrize("language", ["mixed", "unknown"])
def test_safety_header_falls_back_to_english(language: str) -> None:
    result = respond_node(
        {
            "language": language,
            "request": ServiceRequest(),
            "safety_steps": ["Stay away from the danger area."],
        }
    )

    assert result["reply"].startswith(SAFETY_HEADERS["en"])


def test_missing_language_falls_back_to_english() -> None:
    result = respond_node(
        {
            "request": ServiceRequest(),
            "safety_steps": ["Stay away from the danger area."],
        }
    )

    assert result["reply"].startswith(SAFETY_HEADERS["en"])


def test_reply_without_search_status_keeps_confirmation() -> None:
    request = ServiceRequest(
        service="plumber",
        city="Hyderabad",
        urgency="today",
        time_window="evening",
    )

    result = respond_node(
        {
            "language": "en",
            "request": request,
            "safety_steps": [],
        }
    )

    assert result["reply"] == "Got it. Looking for a plumber in Hyderabad (today)."


def test_reply_without_safety_steps_has_no_safety_header() -> None:
    result = respond_node(
        {
            "language": "te",
            "request": ServiceRequest(),
        }
    )

    assert "Safety first:" not in result["reply"]
    assert SAFETY_HEADERS["te"] not in result["reply"]


@pytest.mark.parametrize(
    ("language", "intent"),
    [
        ("en", "greeting"),
        ("te", "greeting"),
        ("hi", "greeting"),
        ("en", "thanks"),
        ("te", "thanks"),
        ("hi", "thanks"),
    ],
)
def test_intent_responses_do_not_require_request(language: str, intent: str) -> None:
    result = respond_node({"language": language, "intent": intent})

    assert result["reply"] == TEMPLATES[language][intent]


def test_missing_request_asks_for_service() -> None:
    result = respond_node({"language": "en"})

    assert result["reply"] == clarify_question("service", "en")


@pytest.mark.parametrize("language", ["en", "te", "hi"])
def test_missing_service_asks_localized_question(language: str) -> None:
    result = respond_node(
        {
            "language": language,
            "request": ServiceRequest(),
        }
    )

    assert result["reply"] == clarify_question("service", language)


@pytest.mark.parametrize("language", ["en", "te", "hi"])
def test_missing_city_asks_localized_location_question(language: str) -> None:
    result = respond_node(
        {
            "language": language,
            "request": ServiceRequest(
                service="plumber",
                urgency="today",
            ),
        }
    )

    assert result["reply"] == clarify_question("location", language)


@pytest.mark.parametrize("language", ["en", "te", "hi"])
def test_missing_time_window_asks_localized_question(language: str) -> None:
    result = respond_node(
        {
            "language": language,
            "request": ServiceRequest(
                service="plumber",
                city="Hyderabad",
                urgency="today",
            ),
        }
    )

    assert result["reply"] == clarify_question("time_window", language)


@pytest.mark.parametrize("language", ["en", "te", "hi"])
def test_complete_request_returns_confirmation(language: str) -> None:
    result = respond_node(
        {
            "language": language,
            "request": ServiceRequest(
                service="plumber",
                city="Hyderabad",
                urgency="today",
                time_window="evening",
            ),
        }
    )

    assert result["reply"] == TEMPLATES[language]["ok"].format(
        service="plumber",
        city="Hyderabad",
        urgency="today",
    )


def test_emergency_safety_steps_appear_before_clarification() -> None:
    result = respond_node(
        {
            "language": "en",
            "request": ServiceRequest(
                service="plumber",
                urgency="emergency",
            ),
            "safety_steps": [
                "Stay away from the danger area.",
                "Contact emergency services if needed.",
            ],
        }
    )

    reply = result["reply"]

    assert reply.startswith("Safety first:")
    assert reply.index("Stay away from the danger area.") < reply.index(
        clarify_question("location", "en")
    )


def test_greeting_does_not_include_safety_steps() -> None:
    result = respond_node(
        {
            "language": "en",
            "intent": "greeting",
            "safety_steps": ["Stay away from the danger area."],
        }
    )

    assert result["reply"] == TEMPLATES["en"]["greeting"]
    assert "Safety first:" not in result["reply"]


def test_confirmation_reply_formats_service_name() -> None:
    result = respond_node(
        {
            "language": "en",
            "request": ServiceRequest(
                service="water_tanker",
                city="Hyderabad",
                urgency="today",
                time_window="evening",
            ),
        }
    )

    assert "water tanker" in result["reply"]
    assert "water_tanker" not in result["reply"]


@pytest.fixture
def sample_providers() -> list[ProviderResult]:
    return [
        {
            "name": "Ravi Plumbing",
            "area": "Kukatpally",
            "rating": 4.8,
            "price_min": 300,
            "price_max": 800,
        },
        {
            "name": "Sri Sai Services",
            "area": "Miyapur",
            "rating": 4.5,
            "price_min": 400,
            "price_max": 900,
        },
    ]


@pytest.mark.parametrize("language", ["en", "te", "hi"])
def test_provider_results_are_localized(
    language: str,
    sample_providers: list[ProviderResult],
) -> None:
    result = respond_node(
        {
            "language": language,
            "request": ServiceRequest(
                service="plumber",
                city="Hyderabad",
                urgency="today",
                time_window="evening",
            ),
            "providers": sample_providers,
            "provider_search_status": "found",
        }
    )

    reply = result["reply"]

    assert TEMPLATES[language]["providers"] in reply
    assert "Ravi Plumbing" in reply
    assert "Sri Sai Services" in reply
    assert "Kukatpally" in reply
    assert "4.8/5" in reply
    assert "₹300–₹800" in reply


def test_mixed_language_uses_english_provider_format(
    sample_providers: list[ProviderResult],
) -> None:
    result = respond_node(
        {
            "language": "mixed",
            "request": ServiceRequest(
                service="plumber",
                city="Hyderabad",
                urgency="today",
                time_window="evening",
            ),
            "providers": sample_providers,
            "provider_search_status": "found",
        }
    )

    assert TEMPLATES["en"]["providers"] in result["reply"]
    assert "Ravi Plumbing" in result["reply"]


@pytest.mark.parametrize(
    ("language", "expected_intro", "expected_heading"),
    [
        (
            "en",
            "Search results for plumber in Hyderabad (today):",
            "Matching providers:",
        ),
        (
            "te",
            "Hyderabadలో plumber కోసం (today) శోధన ఫలితాలు:",
            "మీ అవసరానికి సరిపోలే సర్వీస్ ప్రొవైడర్లు:",
        ),
        (
            "hi",
            "Hyderabad में plumber के लिए (today) खोज के परिणाम:",
            "आपकी ज़रूरत से मेल खाने वाले सर्विस प्रोवाइडर:",
        ),
    ],
)
def test_completed_search_uses_matching_provider_wording(
    language: str,
    expected_intro: str,
    expected_heading: str,
    sample_providers: list[ProviderResult],
) -> None:
    result = respond_node(
        {
            "language": language,
            "request": ServiceRequest(
                service="plumber",
                city="Hyderabad",
                urgency="today",
                time_window="evening",
            ),
            "providers": sample_providers,
            "provider_search_status": "found",
        }
    )

    reply = result["reply"]

    assert expected_intro in reply
    assert expected_heading in reply
    assert "available providers" not in reply.lower()
    assert "Looking for" not in reply


@pytest.mark.parametrize(
    ("language", "expected_intro", "expected_message"),
    [
        (
            "en",
            "I searched for a plumber in Hyderabad (today).",
            "Please try another city.",
        ),
        (
            "te",
            "Hyderabadలో plumber కోసం (today) వెతికాను.",
            "దయచేసి మరో నగరాన్ని ప్రయత్నించండి.",
        ),
        (
            "hi",
            "मैंने Hyderabad में plumber के लिए (today) खोज की।",
            "कृपया किसी दूसरे शहर में प्रयास करें।",
        ),
    ],
)
def test_no_providers_suggests_another_city_not_area(
    language: str,
    expected_intro: str,
    expected_message: str,
) -> None:
    result = respond_node(
        {
            "language": language,
            "request": ServiceRequest(
                service="plumber",
                city="Hyderabad",
                urgency="today",
                time_window="evening",
            ),
            "providers": [],
            "provider_search_status": "not_found",
        }
    )

    reply = result["reply"]

    assert expected_intro in reply
    assert expected_message in reply
    assert "another area" not in reply.lower()
    assert "వేరే ప్రాంతం" not in reply
    assert "दूसरा क्षेत्र" not in reply


@pytest.mark.parametrize("language", ["en", "te", "hi"])
def test_no_matching_providers_returns_localized_message(language: str) -> None:
    result = respond_node(
        {
            "language": language,
            "request": ServiceRequest(
                service="plumber",
                city="Hyderabad",
                urgency="today",
                time_window="evening",
            ),
            "providers": [],
            "provider_search_status": "not_found",
        }
    )

    assert TEMPLATES[language]["no_providers"] in result["reply"]


def test_provider_response_shows_at_most_three_providers() -> None:
    providers: list[ProviderResult] = [
        {
            "name": f"Provider {index}",
            "area": "Hyderabad",
            "rating": 4.5,
            "price_min": 300,
            "price_max": 800,
        }
        for index in range(1, 5)
    ]

    result = respond_node(
        {
            "language": "en",
            "request": ServiceRequest(
                service="plumber",
                city="Hyderabad",
                urgency="today",
                time_window="evening",
            ),
            "providers": providers,
            "provider_search_status": "found",
        }
    )

    assert "Provider 1" in result["reply"]
    assert "Provider 2" in result["reply"]
    assert "Provider 3" in result["reply"]
    assert "Provider 4" not in result["reply"]


def test_provider_search_error_keeps_normal_confirmation() -> None:
    result = respond_node(
        {
            "language": "en",
            "request": ServiceRequest(
                service="plumber",
                city="Hyderabad",
                urgency="today",
                time_window="evening",
            ),
            "provider_search_status": "error",
        }
    )

    assert result["reply"] == "Got it. Looking for a plumber in Hyderabad (today)."
