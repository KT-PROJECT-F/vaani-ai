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
        ("Ghar mein paani nahi aa raha", "mixed"),
        ("Naku plumber kavali", "mixed"),
        ("Plumber ventane kavali", "mixed"),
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
        lambda kind: [model],
    )

    assert llm_detect_language("Naku plumber kavali") == "te"
    model.invoke.assert_called_once()


def test_llm_detect_language_gemini_list_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    model = Mock()
    model.invoke.return_value = Mock(content=[{"type": "text", "text": "en"}])
    monkeypatch.setattr(language_module, "get_chat_models", lambda kind: [model])

    assert llm_detect_language("Please send a plumber") == "en"


def test_llm_detect_language_gemini_mixed_content_blocks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    model = Mock()
    model.invoke.return_value = Mock(
        content=[
            {"type": "image", "image": "ignored"},
            {"type": "text", "text": "mixed"},
        ]
    )
    monkeypatch.setattr(language_module, "get_chat_models", lambda kind: [model])

    assert llm_detect_language("Naku plumber kavali") == "mixed"


def test_llm_detect_language_gemini_invalid_list_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    model = Mock()
    model.invoke.return_value = Mock(content=[{"type": "text", "text": "Hindi"}])
    monkeypatch.setattr(language_module, "get_chat_models", lambda kind: [model])

    assert llm_detect_language("Naku plumber kavali") is None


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
    monkeypatch.setattr(language_module, "get_chat_models", lambda kind: [])

    assert llm_detect_language("Naku plumber kavali") is None


def test_node_uses_llm_result(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(language_module, "llm_detect_language", lambda text: "te")

    result = detect_language_node({"message": "Naku plumber kavali"})

    assert result["language"] == "te"


def test_node_falls_back_to_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(language_module, "llm_detect_language", lambda text: None)

    result = detect_language_node({"message": "Ghar mein paani nahi aa raha"})

    assert result["language"] == "mixed"


@pytest.mark.parametrize(
    ("previous_language", "message"),
    [
        ("te", "Plumber"),
        ("te", "AC Repair"),
        ("te", "Hyderabad"),
        ("te", "Morning"),
        ("te", "Plumber."),
        ("te", "Morning!"),
        ("te", "Thanks"),
        ("te", "Thank you"),
        ("hi", "Plumber"),
        ("hi", "Hyderabad"),
        ("hi", "Evening"),
        ("hi", "Plumber."),
        ("hi", "Morning!"),
        ("hi", "Thanks"),
        ("hi", "Thank you"),
        ("mixed", "Morning"),
        ("mixed", "Thanks"),
        ("en", "Morning"),
    ],
)
def test_node_preserves_language_for_known_short_answers(
    previous_language: str,
    message: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    llm = Mock(side_effect=AssertionError("LLM should not be called"))
    monkeypatch.setattr(language_module, "llm_detect_language", llm)

    result = detect_language_node({"message": message, "language": previous_language})

    assert result["language"] == previous_language
    llm.assert_not_called()


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        ({"message": "Plumber"}, "en"),
        (
            {
                "message": "I need a plumber in Hyderabad tomorrow",
                "language": "te",
            },
            "en",
        ),
    ],
)
def test_node_detects_unpreserved_short_answers_and_sentences(
    state: dict[str, str],
    expected: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    llm = Mock(return_value=expected)
    monkeypatch.setattr(language_module, "llm_detect_language", llm)

    result = detect_language_node(state)

    assert result["language"] == expected
    llm.assert_called_once_with(state["message"])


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


@pytest.mark.parametrize(
    ("previous_language", "city", "expected"),
    [
        ("te", "Guntur", "te"),
        ("hi", "Hyderabad", "hi"),
    ],
)
def test_node_preserves_language_for_city_only_reply(
    previous_language: str,
    city: str,
    expected: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    llm = Mock(side_effect=AssertionError("LLM should not be called"))
    monkeypatch.setattr(language_module, "llm_detect_language", llm)

    result = detect_language_node(
        {
            "message": city,
            "language": previous_language,
        }
    )

    assert result["language"] == expected
    llm.assert_not_called()


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("మా ఇంట్లో కరెంట్ పోయింది", "te"),
        ("मेरे घर की बिजली चली गई", "hi"),
        ("Ghar mein paani nahi aa raha", "mixed"),
        ("Naku plumber kavali", "mixed"),
        ("Please send a plumber", "en"),
    ],
)
def test_node_falls_back_to_rules_when_llm_unavailable(
    message: str,
    expected: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    llm = Mock(return_value=None)
    monkeypatch.setattr(language_module, "llm_detect_language", llm)

    result = detect_language_node({"message": message})

    assert result["language"] == expected
