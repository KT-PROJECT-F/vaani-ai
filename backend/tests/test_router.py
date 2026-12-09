import pytest

from app.agent.schemas import ServiceRequest
from app.llm.router import invoke_structured


class FakeModel:
    def __init__(self, *, result=None, error=None):
        self.result = result
        self.error = error

    def with_structured_output(self, schema):
        return self

    def invoke(self, messages):
        if self.error:
            raise self.error
        return self.result


@pytest.mark.parametrize(
    "json_output",
    [
        '{"service": "plumber", "city": "Guntur"}',
        '```json\n{"service": "plumber", "city": "Guntur"}\n```',
    ],
)
def test_recovers_json_from_tool_use_failed(monkeypatch, json_output):
    groq = FakeModel(
        error=RuntimeError(f"tool_use_failed: generated output: {json_output}")
    )
    monkeypatch.setattr("app.llm.router.get_chat_models", lambda kind="fast": [groq])

    result = invoke_structured(ServiceRequest, "system prompt", "Need a plumber")

    assert isinstance(result, ServiceRequest)
    assert result.service == "plumber"
    assert result.city == "Guntur"


def test_invalid_recovered_json_uses_next_provider(monkeypatch):
    groq = FakeModel(
        error=RuntimeError(
            'tool_use_failed: {"service": "invalid_service", "city": "Guntur"}'
        )
    )
    gemini = FakeModel(
        result=ServiceRequest(service="electrician", city="Hyderabad")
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

    assert result.service == "electrician"
    assert result.city == "Hyderabad"


def test_does_not_recover_unrelated_error_metadata(monkeypatch):
    groq = FakeModel(
        error=RuntimeError(
            'tool_use_failed: {"service": "plumber", "city": "Guntur"}; '
            'generated output: {"service": "invalid_service", "city": "Guntur"}'
        )
    )
    gemini = FakeModel(
        result=ServiceRequest(service="electrician", city="Hyderabad")
    )
    monkeypatch.setattr(
        "app.llm.router.get_chat_models",
        lambda kind="fast": [groq, gemini],
    )

    result = invoke_structured(
        ServiceRequest, "system prompt", "Need an electrician"
    )

    assert result.service == "electrician"
    assert result.city == "Hyderabad"
