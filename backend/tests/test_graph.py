from contextlib import nullcontext
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any
from unittest.mock import Mock
from uuid import UUID

import pytest
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import MemorySaver

import app.agent.graph as graph_module
from app.agent.graph import build_graph, route_after_intent, run_agent
from app.agent.nodes import language as language_module
from app.agent.nodes.booking import BookingStatus
from app.agent.nodes.clarify import clarify_question
from app.agent.schemas import ServiceRequest
from app.agent.state import Intent, ProviderResult


def empty_provider_searcher(
    service: str,
    city: str,
    area: str | None,
) -> list[ProviderResult]:
    """Avoid database access in graph tests that do not test provider search."""
    return []


@pytest.mark.parametrize(
    ("intent", "expected"),
    [
        ("greeting", "respond"),
        ("thanks", "respond"),
        ("service_request", "extract_details"),
        ("other", "extract_details"),
    ],
)
def test_route_after_intent(intent: Intent, expected: str) -> None:
    assert route_after_intent({"intent": intent}) == expected


def test_route_after_intent_missing() -> None:
    assert route_after_intent({}) == "extract_details"


@pytest.mark.parametrize(
    "message",
    [
        "Check my booking status",
        "Where is my booking?",
        "Is my booking confirmed?",
        "Show my latest booking",
    ],
)
def test_route_after_intent_sends_booking_status_to_lookup(message: str) -> None:
    assert route_after_intent({"message": message, "intent": "service_request"}) == "booking_status"


def test_graph_returns_booking_status_from_injected_lookup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(language_module, "llm_detect_language", lambda text: "en")
    session_id = UUID("12345678-1234-5678-1234-567812345678")
    lookup_calls: list[UUID] = []

    def booking_lookup(lookup_session_id: UUID) -> BookingStatus:
        lookup_calls.append(lookup_session_id)
        return {
            "provider_name": "Asha Services",
            "service_name": "Plumbing",
            "slot_start": datetime(2026, 12, 31, 10, 0, tzinfo=UTC),
            "status": "confirmed",
        }

    result = build_graph(booking_lookup=booking_lookup).invoke(
        {"message": "Check my booking status", "session_id": session_id}
    )

    assert result["reply"] == (
        "Your latest booking: Service: Plumbing. Provider: Asha Services. "
        "Slot: Thu, 31 Dec 2026 at 03:30 PM IST. Status: confirmed."
    )
    assert lookup_calls == [session_id]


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

    result = build_graph(
        extractor=fake_llm,
        provider_searcher=empty_provider_searcher,
    ).invoke({"message": "anything"})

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


def test_gas_leak_returns_providers_after_safety_instructions() -> None:
    def fake_extractor(text: str) -> ServiceRequest:
        return ServiceRequest(
            service="plumber",
            problem="Gas leak in the kitchen",
            urgency="emergency",
            city="Guntur",
            time_window="today",
        )

    def fake_searcher(
        service: str,
        city: str,
        area: str | None,
    ) -> list[ProviderResult]:
        return [
            {
                "name": "SafeFlow Plumbing",
                "area": "Brodipet",
                "rating": 4.8,
                "price_min": 500,
                "price_max": 1200,
            }
        ]

    result = build_graph(
        extractor=fake_extractor,
        provider_searcher=fake_searcher,
    ).invoke({"message": "There is a gas leak in my kitchen in Guntur"})

    reply = result["reply"]

    assert result["request"].urgency == "emergency"
    assert result["provider_search_status"] == "found"
    assert "SafeFlow Plumbing" in reply
    assert result["safety_steps"]

    safety_position = reply.index("Safety first:")
    provider_position = reply.index("Matching providers:")

    assert safety_position < provider_position

    for step in result["safety_steps"]:
        assert reply.index(step) < provider_position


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

    result = build_graph(
        extractor=fake_extractor,
        provider_searcher=empty_provider_searcher,
    ).invoke({"message": "hi, my tap is leaking in Guntur"})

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


def test_build_graph_saves_state_with_checkpointer() -> None:
    checkpointer = MemorySaver()
    graph = build_graph(checkpointer=checkpointer)
    config: RunnableConfig = {"configurable": {"thread_id": "integration-session"}}

    graph.invoke({"message": "Hello"}, config=config)

    saved_state = graph.get_state(config)
    assert saved_state.values["reply"] == "Hello! How can I help you today?"


def test_run_agent_uses_session_id_as_thread_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        graph_module,
        "tracing_context",
        lambda session_id=None: nullcontext([]),
    )

    class RecordingGraph:
        def __init__(self) -> None:
            self.input: dict[str, object] | None = None
            self.config: dict[str, object] | None = None

        def invoke(
            self,
            input: dict[str, object],
            config: dict[str, object] | None = None,
        ) -> dict[str, object]:
            self.input = input
            self.config = config
            return {"reply": "recorded"}

    recording_graph = RecordingGraph()

    @lru_cache
    def fake_get_agent() -> RecordingGraph:
        return recording_graph

    monkeypatch.setattr(graph_module, "get_agent", fake_get_agent)

    session_id = UUID("12345678-1234-5678-1234-567812345678")
    result = run_agent("Hello", session_id)

    assert result["reply"] == "recorded"
    assert recording_graph.input == {"message": "Hello", "session_id": session_id}
    assert recording_graph.config == {"configurable": {"thread_id": str(session_id)}}


def test_run_agent_passes_tracing_callbacks_to_graph(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    callback = BaseCallbackHandler()
    monkeypatch.setattr(
        graph_module,
        "tracing_context",
        lambda session_id=None: nullcontext([callback]),
    )

    class RecordingGraph:
        def __init__(self) -> None:
            self.config: dict[str, object] | None = None

        def invoke(
            self,
            input: dict[str, str],
            config: dict[str, object] | None = None,
        ) -> dict[str, str]:
            self.config = config
            return {"reply": "recorded"}

    recording_graph = RecordingGraph()

    @lru_cache
    def fake_get_agent() -> RecordingGraph:
        return recording_graph

    monkeypatch.setattr(graph_module, "get_agent", fake_get_agent)

    session_id = UUID("12345678-1234-5678-1234-567812345678")
    result = run_agent("Hello", session_id)

    assert result["reply"] == "recorded"
    assert recording_graph.config == {
        "configurable": {"thread_id": str(session_id)},
        "callbacks": [callback],
    }


def test_run_agent_without_session_uses_stateless_graph(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        graph_module,
        "tracing_context",
        lambda session_id=None: nullcontext([]),
    )

    class RecordingGraph:
        def __init__(self) -> None:
            self.input: dict[str, object] | None = None
            self.config: dict[str, object] | None = None

        def invoke(
            self,
            input: dict[str, object],
            config: dict[str, object] | None = None,
        ) -> dict[str, object]:
            self.input = input
            self.config = config
            return {"reply": "stateless"}

    recording_graph = RecordingGraph()

    @lru_cache
    def unexpected_persistent_graph() -> RecordingGraph:
        raise AssertionError("A request without a session must not use get_agent")

    monkeypatch.setattr(
        graph_module,
        "get_stateless_agent",
        lambda: recording_graph,
    )
    monkeypatch.setattr(
        graph_module,
        "get_agent",
        unexpected_persistent_graph,
    )

    result = run_agent("Hello")

    assert result["reply"] == "stateless"
    assert recording_graph.input == {"message": "Hello", "session_id": None}
    assert recording_graph.config is None


def test_checkpointed_session_does_not_reuse_previous_turn_safety_data() -> None:
    graph = build_graph(checkpointer=MemorySaver())
    config: RunnableConfig = {"configurable": {"thread_id": "gas-follow-up-session"}}

    first_result = graph.invoke(
        {"message": "gas leak in my kitchen in Guntur"},
        config=config,
    )

    assert first_result["safety_steps"]

    second_result = graph.invoke(
        {"message": "thanks"},
        config=config,
    )

    assert second_result["intent"] == "thanks"
    assert second_result["safety_steps"] == []
    assert second_result["reply"] == ("You're welcome! Let me know if you need a home service.")
    assert "Safety first:" not in second_result["reply"]


def test_get_agent_falls_back_to_memory_when_postgres_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    closed = False
    captured: dict[str, object] = {}
    expected_graph = object()

    class BrokenPool:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        def open(self, wait: bool = False, timeout: float = 30.0) -> None:
            raise OSError("PostgreSQL is unavailable")

        def close(self) -> None:
            nonlocal closed
            closed = True

    settings = graph_module.get_settings().model_copy(
        update={"database_url": "postgresql://user:password@localhost:5432/vaani"}
    )

    def fake_build_graph(
        extractor: object = None,
        checkpointer: object = None,
    ) -> object:
        captured["checkpointer"] = checkpointer
        return expected_graph

    monkeypatch.setattr(graph_module, "get_settings", lambda: settings)
    monkeypatch.setattr(graph_module, "ConnectionPool", BrokenPool)
    monkeypatch.setattr(graph_module, "build_graph", fake_build_graph)

    result = graph_module.get_agent()

    assert result is expected_graph
    assert isinstance(captured["checkpointer"], MemorySaver)
    assert closed


def test_same_session_preserves_language_and_merges_request() -> None:
    checkpointer = MemorySaver()

    def fake_extractor(text: str) -> ServiceRequest:
        if "ప్లంబర్" in text:
            return ServiceRequest(
                service="plumber",
                problem="Plumbing service required",
            )

        return ServiceRequest(
            city="Guntur",
            problem="Guntur",
        )

    graph = build_graph(
        extractor=fake_extractor,
        checkpointer=checkpointer,
    )

    config: RunnableConfig = {"configurable": {"thread_id": "same-session"}}

    first_result = graph.invoke(
        {"message": "నాకు ప్లంబర్ కావాలి"},
        config=config,
    )

    assert first_result["language"] == "te"
    assert first_result["request"].service == "plumber"

    second_result = graph.invoke(
        {"message": "Guntur"},
        config=config,
    )

    assert second_result["language"] == "te"
    assert second_result["request"].service == "plumber"
    assert second_result["request"].city == "Guntur"


def test_different_session_does_not_reuse_previous_request() -> None:
    checkpointer = MemorySaver()

    def fake_extractor(text: str) -> ServiceRequest:
        if "plumber" in text.lower():
            return ServiceRequest(
                service="plumber",
                problem="Plumbing service required",
            )

        return ServiceRequest(
            city="Guntur",
            problem="Guntur",
        )

    graph = build_graph(
        extractor=fake_extractor,
        checkpointer=checkpointer,
    )

    first_config: RunnableConfig = {"configurable": {"thread_id": "first-session"}}
    second_config: RunnableConfig = {"configurable": {"thread_id": "second-session"}}

    graph.invoke(
        {"message": "I need a plumber"},
        config=first_config,
    )

    second_result = graph.invoke(
        {"message": "Guntur"},
        config=second_config,
    )

    assert second_result["request"].service == "unknown"
    assert second_result["request"].city == "Guntur"


def test_new_service_does_not_inherit_previous_emergency_urgency() -> None:
    checkpointer = MemorySaver()

    def fake_extractor(text: str) -> ServiceRequest:
        if "gas leak" in text.lower():
            return ServiceRequest(
                service="plumber",
                problem="Gas leak",
                urgency="emergency",
                city="Guntur",
            )

        return ServiceRequest(
            service="painter",
            problem="Painting required",
            urgency="flexible",
            city="Guntur",
        )

    graph = build_graph(
        extractor=fake_extractor,
        checkpointer=checkpointer,
    )

    config: RunnableConfig = {"configurable": {"thread_id": "urgency-follow-up-session"}}

    first_result = graph.invoke(
        {"message": "gas leak in Guntur"},
        config=config,
    )

    assert first_result["request"].service == "plumber"
    assert first_result["request"].urgency == "emergency"

    second_result = graph.invoke(
        {"message": "also need a painter next week"},
        config=config,
    )

    assert second_result["request"].service == "painter"
    assert second_result["request"].urgency == "flexible"
    assert second_result["request"].city == "Guntur"


@pytest.mark.parametrize(
    ("first_message", "second_message", "expected_language"),
    [
        ("నాకు ప్లంబర్ కావాలి", "Plumber", "te"),
        ("నాకు ప్లంబర్ కావాలి", "AC Repair", "te"),
        ("నాకు ప్లంబర్ కావాలి", "Hyderabad", "te"),
        ("నాకు ప్లంబర్ కావాలి", "Morning", "te"),
        ("నాకు ప్లంబర్ కావాలి", "Plumber.", "te"),
        ("నాకు ప్లంబర్ కావాలి", "Morning!", "te"),
        ("मुझे प्लंबर चाहिए", "Plumber", "hi"),
        ("मुझे प्लंबर चाहिए", "Hyderabad", "hi"),
        ("मुझे प्लंबर चाहिए", "Evening", "hi"),
        ("मुझे प्लंबर चाहिए", "Plumber.", "hi"),
        ("मुझे प्लंबर चाहिए", "Morning!", "hi"),
    ],
)
def test_checkpointed_graph_preserves_language_for_short_answers(
    first_message: str,
    second_message: str,
    expected_language: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    llm = Mock(side_effect=AssertionError("LLM should not be called"))
    monkeypatch.setattr(language_module, "llm_detect_language", llm)

    graph = build_graph(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "short-answer-session"}}

    first_result = graph.invoke({"message": first_message}, config=config)
    assert first_result["language"] == expected_language

    second_result = graph.invoke({"message": second_message}, config=config)
    assert second_result["language"] == expected_language

    llm.assert_not_called()


def test_checkpointed_graph_uses_english_without_previous_language(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(language_module, "llm_detect_language", lambda text: "en")

    graph = build_graph(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "fresh-english-session"}}

    result = graph.invoke({"message": "Plumber"}, config=config)

    assert result["language"] == "en"


def test_checkpointed_graph_switches_to_english_for_full_sentence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    llm = Mock(return_value="en")
    monkeypatch.setattr(language_module, "llm_detect_language", llm)

    graph = build_graph(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "language-switch-session"}}

    first_result = graph.invoke(
        {"message": "నాకు ప్లంబర్ కావాలి"},
        config=config,
    )
    assert first_result["language"] == "te"

    message = "I need a plumber in Hyderabad tomorrow"
    second_result = graph.invoke({"message": message}, config=config)

    assert second_result["language"] == "en"
    llm.assert_called_once_with(message)


def test_run_agent_continues_when_tracing_callback_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A tracing callback failure must not interrupt agent execution."""
    callback_calls: list[bool] = []
    model_results: list[str] = []

    class BrokenTracingCallback(BaseCallbackHandler):
        def on_chat_model_start(self, *args: Any, **kwargs: Any) -> None:
            callback_calls.append(True)
            raise RuntimeError("Simulated tracing failure")

    callback = BrokenTracingCallback()

    monkeypatch.setattr(
        graph_module,
        "tracing_context",
        lambda session_id=None: nullcontext([callback]),
    )

    model = FakeListChatModel(
        responses=["Tracing test response"],
    )

    def extractor(text: str) -> ServiceRequest:
        response = model.invoke("Test tracing callback")
        model_results.append(str(response.content))

        return ServiceRequest(
            service="plumber",
            problem="Kitchen sink leaking",
            urgency="today",
            city="Guntur",
            time_window="evening",
        )

    agent = build_graph(
        extractor=extractor,
        provider_searcher=empty_provider_searcher,
    )
    monkeypatch.setattr(
        graph_module,
        "get_stateless_agent",
        lambda: agent,
    )

    result = run_agent("Need a plumber in Guntur")

    assert callback_calls == [True]
    assert model_results == ["Tracing test response"]
    assert result["request"].service == "plumber"
    assert result["request"].city == "Guntur"
    assert result["request"].urgency == "today"


def test_graph_uses_injected_provider_searcher() -> None:
    calls: list[tuple[str, str, str | None]] = []

    def fake_extractor(text: str) -> ServiceRequest:
        return ServiceRequest(
            service="plumber",
            city="Guntur",
            urgency="today",
            time_window="evening",
        )

    def fake_searcher(
        service: str,
        city: str,
        area: str | None,
    ) -> list[ProviderResult]:
        calls.append((service, city, area))
        return [
            {
                "name": "Test Plumbing",
                "area": "Brodipet",
                "rating": 4.5,
                "price_min": 300,
                "price_max": 800,
            }
        ]

    result = build_graph(
        extractor=fake_extractor,
        provider_searcher=fake_searcher,
    ).invoke({"message": "Need a plumber in Guntur this evening"})

    assert calls == [("plumber", "Guntur", None)]
    assert result["provider_search_status"] == "found"
    assert result["providers"][0]["name"] == "Test Plumbing"
    assert "Test Plumbing" in result["reply"]


def test_graph_does_not_search_when_request_is_incomplete() -> None:
    calls: list[str] = []

    def fake_searcher(
        service: str,
        city: str,
        area: str | None,
    ) -> list[ProviderResult]:
        calls.append(service)
        return []

    result = build_graph(
        provider_searcher=fake_searcher,
    ).invoke({"message": "Need a plumber in Guntur"})

    assert calls == []
    assert result["reply"] == clarify_question("time_window", "en")


def test_graph_does_not_search_for_greetings() -> None:
    calls: list[str] = []

    def fake_searcher(
        service: str,
        city: str,
        area: str | None,
    ) -> list[ProviderResult]:
        calls.append(service)
        return []

    result = build_graph(
        provider_searcher=fake_searcher,
    ).invoke({"message": "Hello"})

    assert calls == []
    assert result["intent"] == "greeting"


def test_checkpointed_session_clears_previous_provider_results() -> None:
    checkpointer = MemorySaver()

    def fake_extractor(text: str) -> ServiceRequest:
        if "plumber" in text.lower():
            return ServiceRequest(
                service="plumber",
                city="Guntur",
                urgency="today",
                time_window="evening",
            )

        return ServiceRequest(
            service="unknown",
            city=None,
            time_window=None,
        )

    def fake_searcher(
        service: str,
        city: str,
        area: str | None,
    ) -> list[ProviderResult]:
        return [
            {
                "name": "Test Plumbing",
                "area": "Brodipet",
                "rating": 4.5,
                "price_min": 300,
                "price_max": 800,
            }
        ]

    graph = build_graph(
        extractor=fake_extractor,
        checkpointer=checkpointer,
        provider_searcher=fake_searcher,
    )

    config: RunnableConfig = {"configurable": {"thread_id": "provider-reset-session"}}

    first = graph.invoke(
        {"message": "Need a plumber in Guntur this evening"},
        config=config,
    )
    assert first["providers"]

    second = graph.invoke(
        {"message": "Hello"},
        config=config,
    )

    assert second["providers"] == []
    assert second["provider_search_status"] is None
    assert second["intent"] == "greeting"


def test_booking_status_does_not_modify_existing_service_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        language_module,
        "llm_detect_language",
        lambda text: "en",
    )

    session_id = UUID("12345678-1234-5678-1234-567812345678")
    extractor_calls: list[str] = []
    lookup_calls: list[UUID] = []

    def fake_extractor(text: str) -> ServiceRequest:
        extractor_calls.append(text)
        return ServiceRequest(
            service="plumber",
            problem="Leaking kitchen tap",
            urgency="today",
            city="Guntur",
            area="Brodipet",
            time_window="evening",
        )

    def booking_lookup(lookup_session_id: UUID) -> BookingStatus:
        lookup_calls.append(lookup_session_id)
        return {
            "provider_name": "Asha Services",
            "service_name": "Plumbing",
            "slot_start": datetime(2026, 12, 31, 10, 0, tzinfo=UTC),
            "status": "confirmed",
        }

    graph = build_graph(
        extractor=fake_extractor,
        checkpointer=MemorySaver(),
        provider_searcher=empty_provider_searcher,
        booking_lookup=booking_lookup,
    )

    config: RunnableConfig = {"configurable": {"thread_id": str(session_id)}}

    first_result = graph.invoke(
        {
            "message": "I need a plumber in Guntur",
            "session_id": session_id,
        },
        config=config,
    )

    original_request = first_result["request"]

    second_result = graph.invoke(
        {
            "message": "What is my booking status?",
            "session_id": session_id,
        },
        config=config,
    )

    assert second_result["reply"].startswith("Your latest booking")
    assert second_result["request"] == original_request
    assert extractor_calls == ["I need a plumber in Guntur"]
    assert lookup_calls == [session_id]
