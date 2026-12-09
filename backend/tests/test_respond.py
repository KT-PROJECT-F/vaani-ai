import pytest

from app.agent.nodes.respond import SAFETY_HEADERS, respond_node
from app.agent.schemas import ServiceRequest


@pytest.mark.parametrize(
    "language,expected_header",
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
    )

    result = respond_node(
        {
            "language": "en",
            "request": request,
            "safety_steps": [],
        }
    )

    assert result["reply"] == ("Got it. Looking for a plumber in Hyderabad (today).")


def test_reply_without_safety_steps_has_no_safety_header() -> None:
    result = respond_node(
        {
            "language": "te",
            "request": ServiceRequest(),
        }
    )

    assert "Safety first:" not in result["reply"]
    assert SAFETY_HEADERS["te"] not in result["reply"]
