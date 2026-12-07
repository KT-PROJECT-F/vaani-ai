from unittest.mock import Mock

import pytest
from langchain_core.messages import AIMessage

from app.agent.nodes import language as language_module
from app.agent.nodes.language import (
    detect_language,
    detect_language_node,
    llm_detect_language,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("My sink is leaking", "en"),
        ("మా ఇంట్లో కరెంట్ పోయింది", "te"),
        ("मेरे घर की बिजली चली गई", "hi"),
        ("Ghar mein paani nahi aa raha", "hi"),
        ("Naku plumber kavali", "te"),
        ("Plumber ventane kavali", "te"),
    ],
)
def test_detect_language(text: str, expected: str) -> None:
    assert detect_language(text) == expected


def fake_model(answer: str = "te") -> Mock:
    model = Mock()
    model.invoke.return_value = AIMessage(content=answer)
    return model


def test_llm_detect_language_valid_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    model = fake_model("te")
    monkeypatch.setattr(
        language_module,
        "get_chat_models",
        lambda kind, timeout=None: [model],
    )

    assert llm_detect_language("Naku plumber kavali") == "te"
    model.invoke.assert_called_once()


def test_llm_detect_language_garbage_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    model = fake_model("Telugu")
    monkeypatch.setattr(language_module, "get_chat_models", lambda kind: [model])

    assert llm_detect_language("Naku plumber kavali") is None


def test_llm_detect_language_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    model = Mock()
    model.invoke.side_effect = RuntimeError("API unavailable")
    monkeypatch.setattr(language_module, "get_chat_models", lambda kind: [model])

    assert llm_detect_language("Naku plumber kavali") is None


def test_llm_detect_language_no_models(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(language_module, "get_chat_models", lambda kind, timeout=None: [])

    assert llm_detect_language("Naku plumber kavali") is None


def test_node_uses_llm_result(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(language_module, "llm_detect_language", lambda text: "te")

    result = detect_language_node({"message": "Naku plumber kavali"})

    assert result["language"] == "te"


def test_node_falls_back_to_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(language_module, "llm_detect_language", lambda text: None)

    result = detect_language_node({"message": "Ghar mein paani nahi aa raha"})

    assert result["language"] == "hi"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("మా ఇంట్లో కరెంట్ పోయింది", "te"),
        ("मेरे घर की बिजली चली गई", "hi"),
    ],
)
def test_script_detection_skips_llm(
    text: str,
    expected: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    llm = Mock(side_effect=AssertionError("LLM should not be called"))
    monkeypatch.setattr(language_module, "llm_detect_language", llm)

    result = detect_language_node({"message": text})

    assert result["language"] == expected
    llm.assert_not_called()


def test_llm_detect_language_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    model = Mock()
    model.invoke.side_effect = TimeoutError("Request timed out")

    monkeypatch.setattr(
        language_module,
        "get_chat_models",
        lambda kind, timeout=None: [model],
    )

    assert llm_detect_language("Naku plumber kavali") is None
