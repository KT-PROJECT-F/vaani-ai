import pytest

from app.agent.graph import build_graph, route_after_intent
from app.agent.schemas import ServiceRequest


@pytest.mark.parametrize(
    ("intent", "expected"),
    [
        ("greeting", "respond"),
        ("thanks", "respond"),
        ("service_request", "extract_details"),
        ("other", "extract_details"),
    ],
)
def test_route_after_intent(intent: str, expected: str) -> None:
    assert route_after_intent({"intent": intent}) == expected


def test_graph_with_rule_based_extractor() -> None:
    result = build_graph().invoke({"message": "Need a plumber in Guntur today"})
    assert result["language"] == "en"
    assert result["request"].service == "plumber"
    assert "Guntur" in result["reply"]


def test_graph_uses_injected_extractor() -> None:
    def fake_llm(text: str) -> ServiceRequest:
        return ServiceRequest(service="carpenter", city="Tirupati", urgency="flexible")

    result = build_graph(fake_llm).invoke({"message": "anything"})
    assert result["request"].service == "carpenter"


def test_graph_falls_back_when_extractor_fails() -> None:
    def broken(text: str) -> ServiceRequest:
        raise TimeoutError("rate limited")

    result = build_graph(broken).invoke({"message": "electrician in Hyderabad"})
    assert result["request"].service == "electrician"


def test_safety_first_for_gas() -> None:
    result = build_graph().invoke({"message": "I smell gas in my kitchen in Vijayawada"})
    assert result["request"].urgency == "emergency"
    assert result["safety_steps"]
    assert result["reply"].startswith("Safety first")


def test_asks_for_city_in_telugu() -> None:
    result = build_graph().invoke({"message": "ప్లంబర్ కావాలి"})
    assert result["language"] == "te"
    assert "ఊరు" in result["reply"]


@pytest.mark.parametrize(
    ("message", "expected_language"),
    [
        ("Hello", "en"),
        ("namaskaram", "en"),
        ("నమస్తే", "te"),
    ],
)
def test_greetings_skip_extraction(message: str, expected_language: str) -> None:
    def unexpected_extractor(text: str) -> ServiceRequest:
        raise AssertionError("Extractor must not run for greetings")

    result = build_graph(unexpected_extractor).invoke({"message": message})

    assert result["intent"] == "greeting"
    assert result["language"] == expected_language
    assert result["reply"]


@pytest.mark.parametrize(
    ("message", "expected_language"),
    [
        ("thanks", "en"),
        ("dhanyavadalu", "en"),
        ("धन्यवाद", "hi"),
    ],
)
def test_thanks_skip_extraction(message: str, expected_language: str) -> None:
    def unexpected_extractor(text: str) -> ServiceRequest:
        raise AssertionError("Extractor must not run for thanks")

    result = build_graph(unexpected_extractor).invoke({"message": message})

    assert result["intent"] == "thanks"
    assert result["language"] == expected_language
    assert result["reply"]


def test_service_request_still_uses_extractor() -> None:
    calls: list[str] = []

    def fake_extractor(text: str) -> ServiceRequest:
        calls.append(text)
        return ServiceRequest(
            service="plumber",
            city="Guntur",
            urgency="flexible",
        )

    result = build_graph(fake_extractor).invoke({"message": "hi, my tap is leaking in Guntur"})

    assert result["intent"] == "service_request"
    assert calls == ["hi, my tap is leaking in Guntur"]
    assert result["request"].service == "plumber"


def test_graph_classifies_other() -> None:
    result = build_graph().invoke({"message": "What is the weather?"})
    assert result["intent"] == "other"


def test_graph_classifies_emergency_as_service_request() -> None:
    result = build_graph().invoke({"message": "There is a fire in my kitchen"})
    assert result["intent"] == "service_request"
    assert result["request"].urgency == "emergency"
