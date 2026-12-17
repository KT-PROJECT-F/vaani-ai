"""Tests for clarification question selection."""

import pytest

from app.agent.nodes.clarify import (
    clarify_question,
    missing_fields,
)
from app.agent.schemas import ServiceRequest


def test_missing_fields_when_nothing_is_missing() -> None:
    request = ServiceRequest(
        service="plumber",
        city="Hyderabad",
        area="Gachibowli",
        time_window="evening",
    )

    assert missing_fields(request) == []


def test_missing_fields_when_one_field_is_missing() -> None:
    request = ServiceRequest(
        service="plumber",
        city="Hyderabad",
        area="Gachibowli",
        time_window=None,
    )

    assert missing_fields(request) == ["time_window"]


def test_missing_fields_when_all_fields_are_missing() -> None:
    request = ServiceRequest()

    assert missing_fields(request) == [
        "service",
        "location",
        "time_window",
    ]


@pytest.mark.parametrize(
    ("field", "language", "expected"),
    [
        (
            "service",
            "en",
            "What service do you need?",
        ),
        (
            "service",
            "te",
            "మీకు ఏ సేవ కావాలి?",
        ),
        (
            "service",
            "hi",
            "आपको कौन-सी सेवा चाहिए?",
        ),
        (
            "service",
            "mixed",
            "What service do you need?",
        ),
        (
            "location",
            "en",
            "Which city do you need the service in?",
        ),
        (
            "location",
            "te",
            "మీకు ఏ నగరంలో సేవ కావాలి?",
        ),
        (
            "location",
            "hi",
            "आपको किस शहर में सेवा चाहिए?",
        ),
        (
            "location",
            "mixed",
            "Which city do you need the service in?",
        ),
        (
            "time_window",
            "en",
            "When would you like the service?",
        ),
        (
            "time_window",
            "te",
            "మీకు ఎప్పుడు సేవ కావాలి?",
        ),
        (
            "time_window",
            "hi",
            "आपको सेवा कब चाहिए?",
        ),
        (
            "time_window",
            "mixed",
            "When would you like the service?",
        ),
    ],
)
def test_clarify_question(
    field: str,
    language: str,
    expected: str,
) -> None:
    assert clarify_question(field, language) == expected


def test_clarify_question_rejects_unknown_field() -> None:
    with pytest.raises(ValueError, match="Unsupported clarification field"):
        clarify_question("unknown", "en")


def test_missing_city_when_area_is_available() -> None:
    request = ServiceRequest(
        service="plumber",
        city=None,
        area="Benz Circle",
        time_window="evening",
    )

    assert missing_fields(request) == ["location"]
