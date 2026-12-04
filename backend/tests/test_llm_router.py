from unittest.mock import MagicMock, patch

from langchain_groq import ChatGroq

from app.llm.router import invoke_structured


def test_groq_uses_json_schema_for_structured_output() -> None:
    groq = MagicMock(spec=ChatGroq)
    expected = object()
    groq.with_structured_output.return_value.invoke.return_value = expected

    with patch("app.llm.router.get_chat_models", return_value=[groq]):
        result = invoke_structured(dict, "system prompt", "user text")

    groq.with_structured_output.assert_called_once_with(
        dict,
        method="json_schema",
    )
    assert result is expected


def test_fallback_provider_uses_default_structured_output() -> None:
    groq = MagicMock(spec=ChatGroq)
    groq.with_structured_output.side_effect = RuntimeError("Groq failed")

    gemini = MagicMock()
    expected = object()
    gemini.with_structured_output.return_value.invoke.return_value = expected

    with patch("app.llm.router.get_chat_models", return_value=[groq, gemini]):
        result = invoke_structured(dict, "system prompt", "user text")

    assert result is expected
    gemini.with_structured_output.assert_called_once_with(dict)
