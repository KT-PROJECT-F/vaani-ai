import pytest

from app.agent.nodes.clarify import clarify_question
from app.agent.nodes.respond import SAFETY_HEADERS, TEMPLATES, respond_node
from app.agent.schemas import ServiceRequest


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


def test_reply_without_safety_steps_is_unchanged() -> None:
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
