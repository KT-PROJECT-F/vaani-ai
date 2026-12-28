"""Tests for optional Langfuse tracing."""

import builtins
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from langchain_core.callbacks import BaseCallbackHandler

import app.llm.tracing as tracing


@pytest.fixture(autouse=True)
def reset_tracing_state() -> None:
    """Reset cached tracing state between tests."""
    tracing._langfuse_client = None
    tracing._callback_handler = None
    tracing._client_identity = None
    tracing._warning_logged = set()


def test_missing_keys_returns_empty_without_importing_langfuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        tracing,
        "get_settings",
        lambda: SimpleNamespace(
            langfuse_public_key="",
            langfuse_secret_key="",
            langfuse_host="https://cloud.langfuse.com",
        ),
    )

    original_import = builtins.__import__

    def guarded_import(name: str, *args: object, **kwargs: object) -> object:
        if name.startswith("langfuse"):
            raise AssertionError("Langfuse must not be imported without credentials")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)

    assert tracing.get_callbacks() == []


def test_credentials_initialize_client_and_callback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import langfuse
    import langfuse.langchain

    settings = SimpleNamespace(
        langfuse_public_key="public-test-key",
        langfuse_secret_key="secret-test-key",
        langfuse_host="https://test.langfuse.com",
    )
    monkeypatch.setattr(tracing, "get_settings", lambda: settings)

    client = Mock()
    handler = BaseCallbackHandler()
    langfuse_constructor = Mock(return_value=client)
    callback_constructor = Mock(return_value=handler)

    monkeypatch.setattr(langfuse, "Langfuse", langfuse_constructor)
    monkeypatch.setattr(langfuse.langchain, "CallbackHandler", callback_constructor)

    callbacks = tracing.get_callbacks()

    assert callbacks == [handler]
    langfuse_constructor.assert_called_once_with(
        public_key="public-test-key",
        secret_key="secret-test-key",
        host="https://test.langfuse.com",
    )
    callback_constructor.assert_called_once_with(public_key="public-test-key")


def test_callback_is_reused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import langfuse
    import langfuse.langchain

    monkeypatch.setattr(
        tracing,
        "get_settings",
        lambda: SimpleNamespace(
            langfuse_public_key="public-test-key",
            langfuse_secret_key="secret-test-key",
            langfuse_host="https://test.langfuse.com",
        ),
    )

    handler = BaseCallbackHandler()
    langfuse_constructor = Mock(return_value=Mock())
    callback_constructor = Mock(return_value=handler)

    monkeypatch.setattr(langfuse, "Langfuse", langfuse_constructor)
    monkeypatch.setattr(langfuse.langchain, "CallbackHandler", callback_constructor)

    first = tracing.get_callbacks()
    second = tracing.get_callbacks()

    assert first == second == [handler]
    langfuse_constructor.assert_called_once()
    callback_constructor.assert_called_once()


def test_initialization_failure_warns_once(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    import langfuse

    monkeypatch.setattr(
        tracing,
        "get_settings",
        lambda: SimpleNamespace(
            langfuse_public_key="public-test-key",
            langfuse_secret_key="secret-test-key",
            langfuse_host="https://test.langfuse.com",
        ),
    )

    constructor = Mock(side_effect=RuntimeError("connection failed"))
    monkeypatch.setattr(langfuse, "Langfuse", constructor)

    assert tracing.get_callbacks() == []
    assert tracing.get_callbacks() == []

    warnings = [
        record for record in caplog.records if "Langfuse initialization failed" in record.message
    ]
    assert len(warnings) == 1

    assert "secret-test-key" not in caplog.text
    assert "public-test-key" not in caplog.text


def test_missing_one_key_disables_tracing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        tracing,
        "get_settings",
        lambda: SimpleNamespace(
            langfuse_public_key="public-test-key",
            langfuse_secret_key="",
            langfuse_host="https://cloud.langfuse.com",
        ),
    )

    assert tracing.get_callbacks() == []


def test_removing_credentials_clears_cached_client_and_handler(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import langfuse
    import langfuse.langchain

    settings = SimpleNamespace(
        langfuse_public_key="public-test-key",
        langfuse_secret_key="secret-test-key",
        langfuse_host="https://test.langfuse.com",
    )
    monkeypatch.setattr(tracing, "get_settings", lambda: settings)

    client = Mock()
    handler = BaseCallbackHandler()

    monkeypatch.setattr(langfuse, "Langfuse", Mock(return_value=client))
    monkeypatch.setattr(
        langfuse.langchain,
        "CallbackHandler",
        Mock(return_value=handler),
    )

    assert tracing.get_callbacks() == [handler]
    assert tracing._langfuse_client is client
    assert tracing._callback_handler is handler

    settings.langfuse_secret_key = ""

    assert tracing.get_callbacks() == []
    assert tracing._langfuse_client is None
    assert tracing._callback_handler is None
    assert tracing._client_identity is None


def test_context_enter_failure_does_not_block_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handler = BaseCallbackHandler()
    monkeypatch.setattr(tracing, "get_callbacks", lambda: [handler])

    class BrokenContext:
        def __enter__(self) -> None:
            raise RuntimeError("enter failed")

        def __exit__(self, *args: object) -> None:
            raise AssertionError("exit must not be called")

    import langfuse

    monkeypatch.setattr(
        langfuse,
        "propagate_attributes",
        lambda **kwargs: BrokenContext(),
    )

    with tracing.tracing_context() as callbacks:
        assert callbacks == [handler]


def test_context_exit_failure_does_not_block_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handler = BaseCallbackHandler()
    monkeypatch.setattr(tracing, "get_callbacks", lambda: [handler])

    class BrokenExitContext:
        def __enter__(self) -> None:
            return None

        def __exit__(self, *args: object) -> None:
            raise RuntimeError("exit failed")

    import langfuse

    monkeypatch.setattr(
        langfuse,
        "propagate_attributes",
        lambda **kwargs: BrokenExitContext(),
    )

    with tracing.tracing_context() as callbacks:
        assert callbacks == [handler]


def test_context_exit_failure_preserves_agent_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handler = BaseCallbackHandler()
    monkeypatch.setattr(tracing, "get_callbacks", lambda: [handler])

    class BrokenExitContext:
        def __enter__(self) -> None:
            return None

        def __exit__(self, *args: object) -> None:
            raise RuntimeError("exit failed")

    import langfuse

    monkeypatch.setattr(
        langfuse,
        "propagate_attributes",
        lambda **kwargs: BrokenExitContext(),
    )

    with pytest.raises(ValueError, match="agent failed"), tracing.tracing_context():
        raise ValueError("agent failed")


def test_initialization_warning_logs_exception_type_without_message(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    import langfuse

    monkeypatch.setattr(
        tracing,
        "get_settings",
        lambda: SimpleNamespace(
            langfuse_public_key="public-test-key",
            langfuse_secret_key="secret-test-key",
            langfuse_host="https://test.langfuse.com",
        ),
    )
    monkeypatch.setattr(
        langfuse,
        "Langfuse",
        Mock(side_effect=RuntimeError("secret connection details")),
    )

    with caplog.at_level("WARNING", logger="app.llm.tracing"):
        tracing.get_callbacks()
        tracing.get_callbacks()

    warnings = [record for record in caplog.records if record.name == "app.llm.tracing"]

    assert len(warnings) == 1
    assert "initialization failed (RuntimeError)" in warnings[0].message
    assert "secret connection details" not in caplog.text
    assert "secret-test-key" not in caplog.text
    assert "public-test-key" not in caplog.text


def test_context_entry_warning_logs_once(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    handler = BaseCallbackHandler()
    monkeypatch.setattr(tracing, "get_callbacks", lambda: [handler])

    class BrokenContext:
        def __enter__(self) -> None:
            raise RuntimeError("private context details")

        def __exit__(self, *args: object) -> None:
            raise AssertionError("exit must not be called")

    import langfuse

    monkeypatch.setattr(
        langfuse,
        "propagate_attributes",
        lambda **kwargs: BrokenContext(),
    )

    with caplog.at_level("WARNING", logger="app.llm.tracing"):
        for _ in range(2):
            with tracing.tracing_context() as callbacks:
                assert callbacks == [handler]

    warnings = [record for record in caplog.records if record.name == "app.llm.tracing"]

    assert len(warnings) == 1
    assert "context entry failed (RuntimeError)" in warnings[0].message
    assert "private context details" not in caplog.text


def test_empty_credentials_disable_langfuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "")

    tracing.get_settings.cache_clear()

    try:
        assert tracing.get_callbacks() == []
        assert tracing._langfuse_client is None
        assert tracing._callback_handler is None
    finally:
        tracing.get_settings.cache_clear()
