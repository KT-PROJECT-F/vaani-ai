from typing import TypedDict

import pytest
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.agent.graph import build_graph, route_after_intent
from app.agent.nodes.clarify import clarify_question
from app.agent.schemas import ServiceRequest


class CheckpointTestState(TypedDict, total=False):
    language: str
    request: str
    observed: str


def build_checkpoint_test_graph() -> CompiledStateGraph:
    def inspect_state(state: CheckpointTestState) -> CheckpointTestState:
        return {"observed": (f"{state.get('language')}:{state.get('request')}")}

    builder = StateGraph(CheckpointTestState)
    builder.add_node("inspect", inspect_state)
    builder.add_edge(START, "inspect")
    builder.add_edge("inspect", END)

    return builder.compile(checkpointer=MemorySaver())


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


def test_route_after_intent_missing() -> None:
    assert route_after_intent({}) == "extract_details"


def test_graph_with_rule_based_extractor() -> None:
    result = build_graph().invoke({"message": "Need a plumber in Guntur today"})

    assert result["language"] == "en"
    assert result["request"].service == "plumber"
    assert result["request"].city == "Guntur"
    assert result["request"].urgency == "today"
    assert result["reply"] == clarify_question("time_window", "en")


def test_graph_uses_injected_extractor() -> None:
    def fake_llm(text: str) -> ServiceRequest:
        return ServiceRequest(
            service="carpenter",
            city="Tirupati",
            urgency="flexible",
            time_window="evening",
        )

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
    assert result["reply"] == clarify_question("location", "te")


def test_asks_for_time_window_when_service_and_city_are_present() -> None:
    result = build_graph().invoke({"message": "Need a plumber in Guntur"})

    assert result["request"].service == "plumber"
    assert result["request"].city == "Guntur"
    assert result["reply"] == clarify_question("time_window", "en")


@pytest.mark.parametrize(
    ("message", "expected_language", "expected_reply"),
    [
        ("thanks", "en", "You're welcome! Let me know if you need a home service."),
        # Romanized Telugu is not detected by the current language detector.
        ("dhanyavadalu", "en", "You're welcome! Let me know if you need a home service."),
        (
            "धन्यवाद",
            "hi",
            "आपका स्वागत है! अगर आपको किसी घरेलू सेवा की ज़रूरत हो, तो बताइए।",
        ),
        (
            "ధన్యవాదాలు",
            "te",
            "స్వాగతం! మీకు ఏదైనా గృహ సేవ అవసరమైతే చెప్పండి.",
        ),
    ],
)
def test_thanks_skip_extraction(
    message: str,
    expected_language: str,
    expected_reply: str,
) -> None:
    def unexpected_extractor(text: str) -> ServiceRequest:
        raise AssertionError("Extractor must not run for thanks")

    result = build_graph(unexpected_extractor).invoke({"message": message})

    assert result["intent"] == "thanks"
    assert result["language"] == expected_language
    assert result["reply"] == expected_reply


@pytest.mark.parametrize(
    ("message", "expected_language", "expected_reply"),
    [
        ("Hello", "en", "Hello! How can I help you today?"),
        # Romanized Telugu is not detected by the current language detector.
        ("namaskaram", "en", "Hello! How can I help you today?"),
        ("नमस्ते", "hi", "नमस्ते! आज मैं आपकी कैसे मदद कर सकता हूँ?"),
        ("నమస్తే", "te", "నమస్కారం! ఈరోజు మీకు ఎలా సహాయం చేయగలను?"),
    ],
)
def test_greetings_skip_extraction(
    message: str,
    expected_language: str,
    expected_reply: str,
) -> None:
    def unexpected_extractor(text: str) -> ServiceRequest:
        raise AssertionError("Extractor must not run for greetings")

    result = build_graph(unexpected_extractor).invoke({"message": message})

    assert result["intent"] == "greeting"
    assert result["language"] == expected_language
    assert result["reply"] == expected_reply


def test_service_request_still_uses_extractor() -> None:
    calls: list[str] = []

    def fake_extractor(text: str) -> ServiceRequest:
        calls.append(text)
        return ServiceRequest(
            service="plumber",
            city="Guntur",
            urgency="flexible",
            time_window="evening",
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


def test_checkpoint_restores_same_session_state() -> None:
    graph = build_checkpoint_test_graph()
    config = {"configurable": {"thread_id": "session-1"}}

    graph.invoke(
        {"language": "te", "request": "plumber"},
        config=config,
    )

    result = graph.invoke(
        {"language": "te"},
        config=config,
    )

    assert result["observed"] == "te:plumber"


def test_checkpoint_isolates_different_sessions() -> None:
    graph = build_checkpoint_test_graph()

    graph.invoke(
        {"language": "te", "request": "plumber"},
        config={"configurable": {"thread_id": "session-1"}},
    )

    result = graph.invoke(
        {"language": "hi"},
        config={"configurable": {"thread_id": "session-2"}},
    )

    assert result["observed"] == "hi:None"
