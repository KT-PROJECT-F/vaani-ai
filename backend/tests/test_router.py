import sys
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from app.agent.nodes.extract import extract_details_node
from app.agent.schemas import ServiceRequest
from app.llm.router import get_chat_models, invoke_structured, make_structured_extractor


class GroqError(Exception):
    """Fake Groq exception exposing its structured response body."""

    def __init__(self, body: dict[str, Any]) -> None:
        super().__init__("Error code: 400")
        self.body = body


class FakeModel:
    def __init__(
        self,
        *,
        result: Any = None,
        error: Exception | None = None,
    ) -> None:
        self.result = result
        self.error = error

    def with_structured_output(self, schema: type[Any]) -> "FakeModel":
        return self

    def invoke(self, messages: list[Any]) -> Any:
        if self.error is not None:
            raise self.error
        return self.result


def make_groq_error(failed_generation: str) -> GroqError:
    """Build a Groq error using its actual response structure."""
    return GroqError(
        {
            "error": {
                "message": ("Tool choice is required, but model did not call a tool"),
                "type": "invalid_request_error",
                "code": "tool_use_failed",
                "failed_generation": failed_generation,
            }
        }
    )


def test_recovers_real_groq_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Captured from the actual PR #91 evaluation log.
    groq = FakeModel(
        error=make_groq_error(
            '{"service":"plumber","problem":"Kitchen sink leaking, '
            'water flooding floor","urgency":"today",'
            '"city":"Vijayawada","area":"Benz Circle",'
            '"time_window":"evening"}'
        )
    )

    monkeypatch.setattr(
        "app.llm.router.get_chat_models",
        lambda kind="fast": [groq],
    )

    result = invoke_structured(
        ServiceRequest,
        "system prompt",
        "Kitchen sink is leaking in Vijayawada",
    )

    assert isinstance(result, ServiceRequest)
    assert result.service == "plumber"
    assert result.city == "Vijayawada"
    assert result.area == "Benz Circle"


def test_recovers_fenced_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    groq = FakeModel(
        error=make_groq_error(
            "```json\n"
            '{"service":"water_tanker",'
            '"problem":"Water not coming to the house",'
            '"urgency":"today","city":"Hyderabad",'
            '"area":"Madhapur","time_window":null}\n'
            "```"
        )
    )

    monkeypatch.setattr(
        "app.llm.router.get_chat_models",
        lambda kind="fast": [groq],
    )

    result = invoke_structured(
        ServiceRequest,
        "system prompt",
        "Need a water tanker",
    )

    assert isinstance(result, ServiceRequest)
    assert result.service == "water_tanker"
    assert result.city == "Hyderabad"


def test_recovers_tool_wrapper(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    groq = FakeModel(
        error=make_groq_error(
            '{"name":"json","arguments":'
            '{"service":"electrician",'
            '"problem":"Power outage due to blown fuse",'
            '"urgency":"today","city":"Guntur",'
            '"area":null,"time_window":null}}'
        )
    )

    monkeypatch.setattr(
        "app.llm.router.get_chat_models",
        lambda kind="fast": [groq],
    )

    result = invoke_structured(
        ServiceRequest,
        "system prompt",
        "Power outage in Guntur",
    )

    assert isinstance(result, ServiceRequest)
    assert result.service == "electrician"
    assert result.city == "Guntur"


def test_recovers_service_request_tool_wrapper(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    groq = FakeModel(
        error=make_groq_error(
            '{"name":"serviceRequest","arguments":'
            '{"service":"pest_control",'
            '"problem":"Pest control service required",'
            '"urgency":"flexible","city":"Guntur",'
            '"area":null,"time_window":null}}'
        )
    )

    monkeypatch.setattr(
        "app.llm.router.get_chat_models",
        lambda kind="fast": [groq],
    )

    result = invoke_structured(
        ServiceRequest,
        "system prompt",
        "Need pest control in Guntur",
    )

    assert isinstance(result, ServiceRequest)
    assert result.service == "pest_control"
    assert result.city == "Guntur"


def test_invalid_recovered_json_uses_next_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    groq = FakeModel(error=make_groq_error('{"service":"invalid_service","city":"Guntur"}'))

    gemini = FakeModel(
        result=ServiceRequest(
            service="electrician",
            city="Hyderabad",
        )
    )

    monkeypatch.setattr(
        "app.llm.router.get_chat_models",
        lambda kind="fast": [groq, gemini],
    )

    result = invoke_structured(
        ServiceRequest,
        "system prompt",
        "Need an electrician",
    )

    assert isinstance(result, ServiceRequest)
    assert result.service == "electrician"
    assert result.city == "Hyderabad"


def test_unrelated_error_uses_next_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    groq = FakeModel(
        error=GroqError(
            {
                "error": {
                    "code": "rate_limit_exceeded",
                    "message": "Rate limit reached",
                }
            }
        )
    )

    gemini = FakeModel(
        result=ServiceRequest(
            service="electrician",
            city="Hyderabad",
        )
    )

    monkeypatch.setattr(
        "app.llm.router.get_chat_models",
        lambda kind="fast": [groq, gemini],
    )

    result = invoke_structured(
        ServiceRequest,
        "system prompt",
        "Need an electrician",
    )

    assert isinstance(result, ServiceRequest)
    assert result.service == "electrician"
    assert result.city == "Hyderabad"


def test_malformed_json_uses_next_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    groq = FakeModel(error=make_groq_error('{"service": "plumber", invalid}'))
    gemini = FakeModel(
        result=ServiceRequest(
            service="electrician",
            city="Hyderabad",
        )
    )

    monkeypatch.setattr(
        "app.llm.router.get_chat_models",
        lambda kind="fast": [groq, gemini],
    )

    result = invoke_structured(
        ServiceRequest,
        "system prompt",
        "Need an electrician",
    )

    assert isinstance(result, ServiceRequest)
    assert result.service == "electrician"
    assert result.city == "Hyderabad"


@pytest.mark.parametrize(
    "failed_generation",
    [
        '["plumber","electrician"]',
        "null",
    ],
)
def test_non_dict_recovered_json_uses_next_provider(
    monkeypatch: pytest.MonkeyPatch,
    failed_generation: str,
) -> None:
    groq = FakeModel(error=make_groq_error(failed_generation))

    gemini = FakeModel(
        result=ServiceRequest(
            service="electrician",
            city="Hyderabad",
        )
    )

    monkeypatch.setattr(
        "app.llm.router.get_chat_models",
        lambda kind="fast": [groq, gemini],
    )

    result = invoke_structured(
        ServiceRequest,
        "system prompt",
        "Need an electrician",
    )

    assert isinstance(result, ServiceRequest)
    assert result.service == "electrician"
    assert result.city == "Hyderabad"


def test_preserves_groq_daily_limit_when_gemini_also_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    groq_error = RuntimeError(
        "Rate limit reached for model `openai/gpt-oss-20b` "
        "in organization `org_test` service tier `on_demand` "
        "on tokens per day (TPD): Limit 200000, "
        "Used 198837, Requested 1852."
    )
    gemini_error = RuntimeError("Gemini provider unavailable")

    groq = FakeModel(error=groq_error)
    gemini = FakeModel(error=gemini_error)

    monkeypatch.setattr(
        "app.llm.router.get_chat_models",
        lambda kind="fast": [groq, gemini],
    )

    with pytest.raises(ExceptionGroup) as exc_info:
        invoke_structured(
            ServiceRequest,
            "system prompt",
            "Kitchen sink is leaking",
        )

    assert exc_info.value.exceptions == (groq_error, gemini_error)


def test_get_chat_models_returns_empty_when_all_providers_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No cloud or local models are created when all providers are disabled."""
    settings = SimpleNamespace(
        groq_api_key="",
        google_api_key="",
        enable_local_fallbacks=False,
    )

    monkeypatch.setattr(
        "app.llm.router.get_settings",
        lambda: settings,
    )

    assert get_chat_models("fast") == []
    assert get_chat_models("smart") == []


@pytest.mark.parametrize(
    ("groq_enabled", "gemini_enabled", "ollama_enabled", "expected_order"),
    [
        (True, True, False, ["groq", "gemini"]),
        (True, True, True, ["groq", "gemini", "ollama"]),
        (False, True, True, ["gemini", "ollama"]),
        (False, False, True, ["ollama"]),
    ],
)
def test_get_chat_models_provider_order(
    monkeypatch: pytest.MonkeyPatch,
    groq_enabled: bool,
    gemini_enabled: bool,
    ollama_enabled: bool,
    expected_order: list[str],
) -> None:
    """Providers are constructed in order; Ollama is conditional."""
    settings = SimpleNamespace(
        groq_api_key="test-groq-key" if groq_enabled else "",
        groq_model_fast="openai/gpt-oss-20b",
        groq_model_smart="openai/gpt-oss-120b",
        google_api_key="test-google-key" if gemini_enabled else "",
        gemini_model="gemini-3.8-flash",
        enable_local_fallbacks=ollama_enabled,
        ollama_model="llama3.1:8b",
        ollama_base_url="http://localhost:11434",
        ollama_timeout_seconds=90.0,
    )

    monkeypatch.setattr(
        "app.llm.router.get_settings",
        lambda: settings,
    )

    constructed: list[str] = []
    constructor_kwargs: dict[str, dict[str, Any]] = {}

    def make_provider(name: str) -> Callable[..., FakeModel]:
        def constructor(**kwargs: Any) -> FakeModel:
            constructed.append(name)
            constructor_kwargs[name] = kwargs
            return FakeModel(result=ServiceRequest(service="plumber"))

        return constructor

    groq_module = ModuleType("langchain_groq")
    groq_module.ChatGroq = make_provider("groq")  # type: ignore[attr-defined]

    gemini_module = ModuleType("langchain_google_genai")
    gemini_module.ChatGoogleGenerativeAI = make_provider("gemini")  # type: ignore[attr-defined]

    ollama_module = ModuleType("langchain_ollama")
    ollama_module.ChatOllama = make_provider("ollama")  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "langchain_groq", groq_module)
    monkeypatch.setitem(sys.modules, "langchain_google_genai", gemini_module)
    monkeypatch.setitem(sys.modules, "langchain_ollama", ollama_module)

    models = get_chat_models("fast")

    assert constructed == expected_order
    assert len(models) == len(expected_order)
    if ollama_enabled:
        assert constructor_kwargs["ollama"]["client_kwargs"] == {"timeout": 90.0}


def test_invoke_structured_falls_back_to_ollama_after_two_failures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ollama succeeds after both cloud providers fail."""
    attempts: list[str] = []

    class RecordingModel(FakeModel):
        def __init__(
            self,
            name: str,
            *,
            result: Any = None,
            error: Exception | None = None,
        ) -> None:
            super().__init__(result=result, error=error)
            self.name = name

        def invoke(self, messages: list[Any]) -> Any:
            attempts.append(self.name)
            return super().invoke(messages)

    groq = RecordingModel(
        "groq",
        error=RuntimeError("Groq daily token limit reached"),
    )
    gemini = RecordingModel(
        "gemini",
        error=RuntimeError("Gemini quota exhausted"),
    )
    ollama = RecordingModel(
        "ollama",
        result=ServiceRequest(
            service="plumber",
            problem="Kitchen sink leaking",
            urgency="today",
            city="Guntur",
        ),
    )

    monkeypatch.setattr(
        "app.llm.router.get_chat_models",
        lambda kind="fast": [groq, gemini, ollama],
    )

    result = invoke_structured(
        ServiceRequest,
        "system prompt",
        "Kitchen sink is leaking in Guntur",
    )

    assert isinstance(result, ServiceRequest)
    assert result.service == "plumber"
    assert result.city == "Guntur"
    assert attempts == ["groq", "gemini", "ollama"]


def test_extract_falls_back_when_all_providers_fail(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Rule-based extraction runs only after all providers fail."""
    attempts: list[str] = []

    class RecordingModel(FakeModel):
        def __init__(self, name: str) -> None:
            super().__init__(error=RuntimeError(f"{name} unavailable"))
            self.name = name

        def invoke(self, messages: list[Any]) -> Any:
            attempts.append(self.name)
            return super().invoke(messages)

    providers = [
        RecordingModel("groq"),
        RecordingModel("gemini"),
        RecordingModel("ollama"),
    ]

    monkeypatch.setattr(
        "app.llm.router.get_chat_models",
        lambda kind="fast": providers,
    )

    extractor = make_structured_extractor()

    assert extractor is not None

    result = extract_details_node(
        {"message": "Kitchen sink is leaking in Guntur"},
        extractor,
    )

    request = result["request"]
    assert attempts == ["groq", "gemini", "ollama"]
    assert isinstance(request, ServiceRequest)
    assert request.service == "plumber"
    assert request.city == "Guntur"
