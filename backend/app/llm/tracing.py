"""Optional Langfuse tracing integration."""

import logging
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from threading import Lock
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_langfuse_client: object | None = None
_callback_handler: BaseCallbackHandler | None = None
_client_identity: tuple[str, str, str] | None = None
_warning_logged: set[str] = set()
_warning_lock = Lock()
_initialization_lock = Lock()


def _warn_once(operation: str, error: Exception) -> None:
    """Log a tracing failure once per operation without exposing credentials."""
    with _warning_lock:
        if operation not in _warning_logged:
            logger.warning(
                "Langfuse %s failed (%s); continuing without tracing.",
                operation,
                type(error).__name__,
            )
            _warning_logged.add(operation)


def get_callbacks() -> list[BaseCallbackHandler]:
    """Return Langfuse callbacks when configured, otherwise an empty list."""
    global _langfuse_client, _callback_handler, _client_identity

    try:
        settings = get_settings()
        public_key = settings.langfuse_public_key
        secret_key = settings.langfuse_secret_key
        host = settings.langfuse_host
    except Exception as error:  # noqa: BLE001 - tracing must not break the agent
        _warn_once("configuration", error)
        return []

    if not public_key or not secret_key:
        with _initialization_lock:
            _langfuse_client = None
            _callback_handler = None
            _client_identity = None
        return []

    identity = (public_key, secret_key, host)

    with _initialization_lock:
        if _callback_handler is not None and _client_identity == identity:
            return [_callback_handler]

        try:
            from langfuse import Langfuse
            from langfuse.langchain import CallbackHandler

            _langfuse_client = Langfuse(
                public_key=public_key,
                secret_key=secret_key,
                host=host,
            )

            _callback_handler = CallbackHandler(public_key=public_key)
            _client_identity = identity

            return [_callback_handler]

        except Exception as error:  # noqa: BLE001 - tracing must not break the agent
            _langfuse_client = None
            _callback_handler = None
            _client_identity = None
            _warn_once("initialization", error)
            return []


@contextmanager
def tracing_context(
    session_id: UUID | None = None,
) -> Iterator[list[BaseCallbackHandler]]:
    """Propagate chat trace attributes and provide Langfuse callbacks."""
    callbacks = get_callbacks()

    if not callbacks:
        yield []
        return

    try:
        from langfuse import propagate_attributes

        context = propagate_attributes(
            session_id=str(session_id) if session_id else None,
            trace_name="vaani-chat",
            metadata={"feature": "chat"},
        )
    except Exception as error:  # noqa: BLE001 - tracing must not break the agent
        _warn_once("context creation", error)
        yield callbacks
        return

    try:
        context.__enter__()
    except Exception as error:  # noqa: BLE001 - tracing must not break the agent
        _warn_once("context entry", error)
        yield callbacks
        return

    try:
        yield callbacks
    except BaseException:
        exc_info = sys.exc_info()
        try:
            context.__exit__(*exc_info)
        except Exception as error:  # noqa: BLE001 - preserve the agent exception
            _warn_once("context exit", error)
        raise
    else:
        try:
            context.__exit__(None, None, None)
        except Exception as error:  # noqa: BLE001 - tracing must not break the agent
            _warn_once("context exit", error)
