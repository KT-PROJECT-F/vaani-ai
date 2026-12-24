import base64
import sys
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from app.agent.schemas import PhotoDiagnosis
from app.llm import vision


class FakeModel:
    def __init__(
        self,
        result: Any = None,
        error: Exception | None = None,
    ) -> None:
        self.result = result
        self.error = error
        self.messages: list[Any] | None = None

    def with_structured_output(self, schema: type[Any]) -> "FakeModel":
        assert schema is PhotoDiagnosis
        return self

    def invoke(self, messages: list[Any]) -> Any:
        self.messages = messages
        if self.error is not None:
            raise self.error
        return self.result


def setup_fake_gemini(
    monkeypatch: pytest.MonkeyPatch,
    *,
    result: Any = None,
    error: Exception | None = None,
) -> tuple[FakeModel, list[dict[str, Any]]]:
    fake_model = FakeModel(result=result, error=error)
    constructor_calls: list[dict[str, Any]] = []

    def constructor(**kwargs: Any) -> FakeModel:
        constructor_calls.append(kwargs)
        return fake_model

    fake_module = ModuleType("langchain_google_genai")
    fake_module.ChatGoogleGenerativeAI = constructor  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "langchain_google_genai", fake_module)

    settings = SimpleNamespace(
        google_api_key="test-key",
        gemini_model="gemini-test",
        max_image_mb=5,
    )
    monkeypatch.setattr(vision, "get_settings", lambda: settings)

    return fake_model, constructor_calls


def test_missing_api_key_skips_gemini(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    _, calls = setup_fake_gemini(monkeypatch)
    monkeypatch.setattr(
        vision,
        "get_settings",
        lambda: SimpleNamespace(
            google_api_key="",
            max_image_mb=5,
            gemini_model="gemini-test",
        ),
    )

    result = vision.diagnose_photo(b"image", "image/jpeg")

    assert result is None
    assert calls == []
    assert "API key is missing" in caplog.text


def test_empty_image_skips_gemini(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    _, calls = setup_fake_gemini(monkeypatch)

    result = vision.diagnose_photo(b"", "image/jpeg")

    assert result is None
    assert calls == []
    assert "empty image" in caplog.text


def test_unsupported_mime_type_skips_gemini(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    _, calls = setup_fake_gemini(monkeypatch)

    result = vision.diagnose_photo(b"image", "image/gif")

    assert result is None
    assert calls == []
    assert "unsupported image MIME type" in caplog.text


def test_oversized_image_skips_gemini(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    _, calls = setup_fake_gemini(monkeypatch)
    oversized_image = b"x" * (5 * 1024 * 1024 + 1)

    result = vision.diagnose_photo(oversized_image, "image/jpeg")

    assert result is None
    assert calls == []
    assert "image exceeds size limit" in caplog.text


@pytest.mark.parametrize(
    "error",
    [
        RuntimeError("Gemini API failed"),
        TimeoutError("Gemini request timed out"),
    ],
    ids=["api-error", "timeout"],
)
def test_gemini_failure_returns_none_and_logs(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    error: Exception,
) -> None:
    setup_fake_gemini(monkeypatch, error=error)

    result = vision.diagnose_photo(b"image", "image/jpeg")

    assert result is None
    assert f"Photo diagnosis failed ({type(error).__name__})" in caplog.text


def test_success_sends_base64_image_mime_and_note(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    diagnosis = PhotoDiagnosis(
        service="plumber",
        problem="Kitchen tap is leaking",
        hazard=False,
        confidence=0.95,
    )
    fake_model, calls = setup_fake_gemini(monkeypatch, result=diagnosis)

    image = b"fake-jpeg-image"
    result = vision.diagnose_photo(
        image,
        "image/jpeg",
        note="Kitchen tap is leaking",
        language="te",
    )

    assert result == diagnosis
    assert calls == [
        {
            "model": "gemini-test",
            "google_api_key": "test-key",
            "request_timeout": 20,
        }
    ]

    assert fake_model.messages is not None
    assert len(fake_model.messages) == 1

    content = fake_model.messages[0].content
    text_block = content[0]
    image_block = content[1]

    assert text_block["type"] == "text"
    assert "Kitchen tap is leaking" in text_block["text"]
    assert "requested language: te" in text_block["text"].lower()

    image_url = image_block["image_url"]["url"]
    expected_base64 = base64.b64encode(image).decode("utf-8")

    assert image_url == f"data:image/jpeg;base64,{expected_base64}"


def test_success_without_optional_note(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    diagnosis = PhotoDiagnosis(
        service="electrician",
        problem="Damaged electrical switch",
        hazard=True,
        confidence=0.9,
    )
    fake_model, _ = setup_fake_gemini(monkeypatch, result=diagnosis)

    result = vision.diagnose_photo(b"image", "image/png")

    assert result == diagnosis
    assert fake_model.messages is not None
    assert "User note:" not in fake_model.messages[0].content[0]["text"]
    assert (
        fake_model.messages[0].content[1]["image_url"]["url"].startswith("data:image/png;base64,")
    )


def test_none_structured_output_returns_none_and_logs(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    setup_fake_gemini(monkeypatch, result=None)

    result = vision.diagnose_photo(b"image", "image/jpeg")

    assert result is None
    assert "empty structured output" in caplog.text


def test_invalid_structured_output_returns_none_and_logs(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    setup_fake_gemini(monkeypatch, result=object())

    result = vision.diagnose_photo(b"image", "image/jpeg")

    assert result is None
    assert "invalid structured output" in caplog.text


class RateLimitError(RuntimeError):
    status_code = 429


def test_rate_limit_error_is_reraised(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    error = RateLimitError("Gemini rate limit exceeded")
    setup_fake_gemini(monkeypatch, error=error)

    with pytest.raises(RateLimitError):
        vision.diagnose_photo(b"image", "image/jpeg")

    assert "Photo diagnosis rate limit reached" in caplog.text


def test_nested_rate_limit_error_is_reraised(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    rate_limit_error = RateLimitError("Gemini rate limit exceeded")
    error = ExceptionGroup(
        "Multiple Gemini failures",
        [RuntimeError("Another provider failed"), rate_limit_error],
    )
    setup_fake_gemini(monkeypatch, error=error)

    with pytest.raises(ExceptionGroup):
        vision.diagnose_photo(b"image", "image/jpeg")

    assert "Photo diagnosis rate limit reached" in caplog.text


def test_rate_limit_helper_detects_response_status_code() -> None:
    error = RuntimeError("Provider request failed")
    error.response = SimpleNamespace(status_code=429)  # type: ignore[attr-defined]

    assert vision.is_rate_limit_error(error) is True


def test_rate_limit_helper_detects_chained_cause() -> None:
    rate_limit_error = RateLimitError("Gemini quota exceeded")

    try:
        raise RuntimeError("Wrapped provider error") from rate_limit_error
    except RuntimeError as error:
        assert vision.is_rate_limit_error(error) is True


def test_rate_limit_helper_rejects_regular_error() -> None:
    assert vision.is_rate_limit_error(RuntimeError("Connection failed")) is False
