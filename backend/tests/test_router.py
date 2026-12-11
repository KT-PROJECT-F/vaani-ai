from typing import Any

import pytest

from app.agent.schemas import ServiceRequest
from app.llm.router import invoke_structured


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
