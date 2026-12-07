import sys
from types import ModuleType, SimpleNamespace
from typing import Any, cast

import pytest
from langchain_core.language_models import BaseChatModel

from app.llm import router


def make_settings(**overrides: Any) -> SimpleNamespace:
    values = {
        "groq_api_key": "",
        "groq_model_fast": "test-groq-fast",
        "groq_model_smart": "test-groq-smart",
        "google_api_key": "",
        "gemini_model": "test-gemini",
        "enable_local_fallbacks": False,
        "ollama_model": "test-ollama",
        "ollama_base_url": "http://localhost:11434",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def install_provider(
    monkeypatch: pytest.MonkeyPatch,
    module_name: str,
    class_name: str,
) -> list[dict[str, Any]]:
    module = ModuleType(module_name)
    calls: list[dict[str, Any]] = []

    def fake_constructor(**kwargs: Any) -> BaseChatModel:
        calls.append(kwargs)
        return cast(BaseChatModel, object())

    setattr(module, class_name, fake_constructor)
    monkeypatch.setitem(sys.modules, module_name, module)
    return calls


def test_groq_language_timeout_and_retries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        router,
        "get_settings",
        lambda: make_settings(groq_api_key="test-key"),
    )
    calls = install_provider(monkeypatch, "langchain_groq", "ChatGroq")

    models = router.get_chat_models("fast", timeout=3.0)

    assert len(models) == 1
    assert calls[0]["timeout"] == 3.0
    assert calls[0]["max_retries"] == 0


def test_gemini_language_timeout_and_retries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        router,
        "get_settings",
        lambda: make_settings(google_api_key="test-key"),
    )
    calls = install_provider(
        monkeypatch,
        "langchain_google_genai",
        "ChatGoogleGenerativeAI",
    )

    models = router.get_chat_models("fast", timeout=3.0)

    assert len(models) == 1
    assert calls[0]["request_timeout"] == 3.0
    assert calls[0]["retries"] == 0


def test_ollama_language_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        router,
        "get_settings",
        lambda: make_settings(enable_local_fallbacks=True),
    )
    calls = install_provider(monkeypatch, "langchain_ollama", "ChatOllama")

    models = router.get_chat_models("fast", timeout=3.0)

    assert len(models) == 1
    assert calls[0]["sync_client_kwargs"] == {"timeout": 3.0}


def test_default_provider_settings_are_preserved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        router,
        "get_settings",
        lambda: make_settings(
            groq_api_key="groq-key",
            google_api_key="google-key",
            enable_local_fallbacks=True,
        ),
    )

    groq_calls = install_provider(monkeypatch, "langchain_groq", "ChatGroq")
    gemini_calls = install_provider(
        monkeypatch,
        "langchain_google_genai",
        "ChatGoogleGenerativeAI",
    )
    ollama_calls = install_provider(monkeypatch, "langchain_ollama", "ChatOllama")

    models = router.get_chat_models()

    assert len(models) == 3
    assert groq_calls[0]["timeout"] == 20
    assert groq_calls[0]["max_retries"] == 1
    assert gemini_calls[0]["request_timeout"] is None
    assert gemini_calls[0]["retries"] == 6
    assert ollama_calls[0]["sync_client_kwargs"] == {}


def test_no_configured_providers_returns_empty_list(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(router, "get_settings", lambda: make_settings())

    assert router.get_chat_models() == []
