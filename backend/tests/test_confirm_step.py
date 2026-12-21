"""Tests for the human-in-the-loop booking confirmation step."""

from datetime import UTC, datetime
from unittest.mock import patch

import pytest

from app.agent.nodes.confirm import confirmation_question, next_confirmation_step
from app.agent.schemas import Language, ServiceRequest


@pytest.fixture
def request_data() -> ServiceRequest:
    return ServiceRequest(
        service="plumber",
        problem="Leaking tap",
        city="Hyderabad",
        area="Gachibowli",
        time_window="morning",
    )


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("en", "Please confirm: Plumber with Ravi"),
        ("te", "దయచేసి నిర్ధారించండి: Ravi"),
        ("hi", "कृपया पुष्टि करें: Ravi"),
    ],
)
def test_confirmation_question_in_supported_languages(
    request_data: ServiceRequest,
    language: Language,
    expected: str,
) -> None:
    result = confirmation_question(
        request_data,
        "Ravi",
        datetime(2026, 12, 19, 4, 30, tzinfo=UTC),
        language,
    )

    assert expected in result
    assert "Sat 19 Dec, 10:00 AM" in result
    assert "₹240–₹720" in result


def test_mixed_language_uses_english(request_data: ServiceRequest) -> None:
    result = confirmation_question(
        request_data,
        "Ravi",
        datetime(2026, 12, 19, 4, 30, tzinfo=UTC),
        "mixed",
    )

    assert result.startswith("Please confirm:")


def test_confirmation_question_converts_utc_to_ist(
    request_data: ServiceRequest,
) -> None:
    result = confirmation_question(
        request_data,
        "Ravi",
        datetime(2026, 12, 19, 4, 30, tzinfo=UTC),
        "en",
    )

    assert "Sat 19 Dec, 10:00 AM" in result


def test_naive_datetime_is_treated_as_ist(
    request_data: ServiceRequest,
) -> None:
    result = confirmation_question(
        request_data,
        "Ravi",
        datetime(2026, 12, 19, 10, 0),
        "en",
    )

    assert "Sat 19 Dec, 10:00 AM" in result


def test_confirmation_question_omits_unavailable_price() -> None:
    request_data = ServiceRequest(service="unknown", city="Hyderabad")

    with patch("app.agent.nodes.confirm.estimate_price", return_value=None):
        result = confirmation_question(
            request_data,
            "Ravi",
            datetime(2026, 12, 19, 4, 30, tzinfo=UTC),
            "en",
        )

    assert "None" not in result
    assert "estimated price" not in result
    assert "₹" not in result


@pytest.mark.parametrize(
    ("language", "reply"),
    [
        ("en", "yes"),
        ("te", "అవును"),
        ("hi", "हाँ"),
    ],
)
def test_yes_confirms_without_follow_up(
    language: Language,
    reply: str,
) -> None:
    assert next_confirmation_step(reply, 0, language) == ("confirmed", None)


@pytest.mark.parametrize(
    ("language", "reply", "expected"),
    [
        ("en", "no", "Okay, I won't book this service."),
        ("te", "లేదు", "సరే, ఈ సేవను బుక్ చేయను."),
        ("hi", "नहीं", "ठीक है, मैं यह सेवा बुक नहीं करूँगा।"),
    ],
)
def test_no_declines_with_localized_message(
    language: Language,
    reply: str,
    expected: str,
) -> None:
    action, message = next_confirmation_step(reply, 0, language)

    assert action == "declined"
    assert message == expected


@pytest.mark.parametrize(
    ("language", "reply", "expected"),
    [
        (
            "en",
            "maybe",
            "I didn't catch that. Would you like me to book it?",
        ),
        ("te", "తెలియదు", "మీ సమాధానం అర్థం కాలేదు. బుక్ చేయాలా?"),
        (
            "hi",
            "पता नहीं",
            "मुझे आपका जवाब समझ नहीं आया। क्या आप बुक करना चाहते हैं?",
        ),
    ],
)
def test_unclear_reply_asks_again(
    language: Language,
    reply: str,
    expected: str,
) -> None:
    action, message = next_confirmation_step(reply, 0, language)

    assert action == "ask_again"
    assert message == expected


@pytest.mark.parametrize(
    ("language", "reply", "expected"),
    [
        (
            "en",
            "maybe",
            "I couldn't confirm your choice. Let's try again later.",
        ),
        (
            "te",
            "తెలియదు",
            "మీ ఎంపికను నిర్ధారించలేకపోయాను. తర్వాత మళ్లీ ప్రయత్నిద్దాం.",
        ),
        (
            "hi",
            "पता नहीं",
            "मैं आपकी पसंद की पुष्टि नहीं कर पाया। बाद में फिर कोशिश करते हैं।",
        ),
    ],
)
def test_second_unclear_reply_gives_up(
    language: Language,
    reply: str,
    expected: str,
) -> None:
    action, message = next_confirmation_step(reply, 1, language)

    assert action == "give_up"
    assert message == expected


def test_mixed_language_uses_english_for_unclear_reply() -> None:
    action, message = next_confirmation_step("maybe", 0, "mixed")

    assert action == "ask_again"
    assert message == "I didn't catch that. Would you like me to book it?"
