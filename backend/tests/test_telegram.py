"""Tests for the Telegram text message webhook."""

import logging
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from fastapi.testclient import TestClient

from app.channels import telegram
from app.core.config import get_settings

WEBHOOK_URL = "/telegram/webhook"
BOT_TOKEN = "test-telegram-token"
CHAT_ID = 123456789
MESSAGE = "I need a plumber in Vijayawada"
REPLY = "I can help you find a plumber in Vijayawada."


@pytest.fixture
def text_update() -> dict:
    return {
        "update_id": 1001,
        "message": {
            "message_id": 1,
            "chat": {"id": CHAT_ID},
            "text": MESSAGE,
        },
    }


@pytest.fixture
def fake_agent(monkeypatch: pytest.MonkeyPatch) -> Mock:
    agent = Mock(return_value={"reply": REPLY})
    monkeypatch.setattr(telegram, "run_agent", agent)
    return agent


@pytest.fixture
def bot_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings().model_copy(update={"telegram_bot_token": BOT_TOKEN})
    monkeypatch.setattr(telegram, "get_settings", lambda: settings)


@pytest.fixture
def fake_http(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[Mock, AsyncMock]:
    response = Mock()
    response.raise_for_status.return_value = None

    http_client = AsyncMock()
    http_client.post.return_value = response

    context_manager = AsyncMock()
    context_manager.__aenter__.return_value = http_client

    constructor = Mock(return_value=context_manager)

    monkeypatch.setattr(
        telegram.httpx,
        "AsyncClient",
        constructor,
    )

    return constructor, http_client.post


def test_text_update_sends_agent_reply(
    client: TestClient,
    text_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_http: tuple[Mock, AsyncMock],
) -> None:
    constructor, post = fake_http

    response = client.post(WEBHOOK_URL, json=text_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}

    fake_agent.assert_called_once_with(MESSAGE)

    constructor.assert_called_once_with(
        timeout=telegram.TELEGRAM_TIMEOUT_SECONDS,
    )

    post.assert_awaited_once_with(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        json={
            "chat_id": CHAT_ID,
            "text": REPLY,
        },
    )


@pytest.mark.parametrize(
    "update",
    [
        {
            "message": {
                "chat": {"id": CHAT_ID},
                "voice": {"file_id": "voice-file"},
            }
        },
        {
            "message": {
                "chat": {"id": CHAT_ID},
                "photo": [{"file_id": "photo-file"}],
            }
        },
        {
            "edited_message": {
                "chat": {"id": CHAT_ID},
                "text": "Edited text",
            }
        },
        {"message": {"chat": {"id": CHAT_ID}}},
        {"message": {"chat": {"id": CHAT_ID}, "text": ""}},
        {"message": {"chat": {"id": CHAT_ID}, "text": "   "}},
        {"update_id": 1002},
    ],
    ids=[
        "voice",
        "photo",
        "edited-message",
        "missing-text",
        "empty-text",
        "whitespace-text",
        "unsupported-update",
    ],
)
def test_non_text_updates_are_ignored(
    client: TestClient,
    update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_http: tuple[Mock, AsyncMock],
    caplog: pytest.LogCaptureFixture,
) -> None:
    constructor, post = fake_http

    with caplog.at_level(logging.INFO):
        response = client.post(WEBHOOK_URL, json=update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "Ignoring" in caplog.text

    fake_agent.assert_not_called()
    constructor.assert_not_called()
    post.assert_not_awaited()


@pytest.mark.parametrize(
    "error",
    [
        httpx.ConnectError("Connection failed"),
        httpx.ReadTimeout("Request timed out"),
    ],
    ids=["connection-error", "timeout"],
)
def test_send_failure_returns_ok(
    client: TestClient,
    text_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_http: tuple[Mock, AsyncMock],
    error: httpx.HTTPError,
    caplog: pytest.LogCaptureFixture,
) -> None:
    _, post = fake_http
    post.side_effect = error

    with caplog.at_level(logging.WARNING):
        response = client.post(WEBHOOK_URL, json=text_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "Telegram sendMessage" in caplog.text
    assert BOT_TOKEN not in caplog.text

    fake_agent.assert_called_once_with(MESSAGE)
    post.assert_awaited_once()


def test_http_status_failure_returns_ok(
    client: TestClient,
    text_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_http: tuple[Mock, AsyncMock],
    caplog: pytest.LogCaptureFixture,
) -> None:
    _, post = fake_http

    request = httpx.Request(
        "POST",
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
    )
    post.return_value = httpx.Response(500, request=request)

    with caplog.at_level(logging.WARNING):
        response = client.post(WEBHOOK_URL, json=text_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "Telegram sendMessage failed" in caplog.text
    assert BOT_TOKEN not in caplog.text

    fake_agent.assert_called_once_with(MESSAGE)
    post.assert_awaited_once()


def test_missing_token_skips_http_call(
    client: TestClient,
    text_update: dict,
    fake_agent: Mock,
    fake_http: tuple[Mock, AsyncMock],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    constructor, post = fake_http

    settings = get_settings().model_copy(update={"telegram_bot_token": ""})
    monkeypatch.setattr(telegram, "get_settings", lambda: settings)

    with caplog.at_level(logging.WARNING):
        response = client.post(WEBHOOK_URL, json=text_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "Telegram bot token is not configured" in caplog.text

    fake_agent.assert_called_once_with(MESSAGE)
    constructor.assert_not_called()
    post.assert_not_awaited()


def test_missing_chat_id_is_ignored(
    client: TestClient,
    fake_agent: Mock,
    bot_settings: None,
    fake_http: tuple[Mock, AsyncMock],
) -> None:
    constructor, post = fake_http

    response = client.post(
        WEBHOOK_URL,
        json={"message": {"text": MESSAGE}},
    )

    assert response.status_code == 200
    assert response.json() == {"ok": True}

    fake_agent.assert_not_called()
    constructor.assert_not_called()
    post.assert_not_awaited()


def test_agent_failure_returns_ok(
    client: TestClient,
    text_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_http: tuple[Mock, AsyncMock],
    caplog: pytest.LogCaptureFixture,
) -> None:
    constructor, post = fake_http
    fake_agent.side_effect = RuntimeError("Agent unavailable")

    with caplog.at_level(logging.ERROR):
        response = client.post(WEBHOOK_URL, json=text_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "Telegram agent execution failed" in caplog.text

    constructor.assert_not_called()
    post.assert_not_awaited()
