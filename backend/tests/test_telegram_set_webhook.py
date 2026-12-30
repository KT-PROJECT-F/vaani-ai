"""Tests for Telegram webhook registration."""

from unittest.mock import MagicMock, Mock

import httpx
import pytest

from app.channels import telegram_set_webhook
from app.core.config import get_settings

BOT_TOKEN = "123456:fake-bot-token"
SECRET = "test-webhook-secret"
WEBHOOK_URL = "https://example.com/telegram/webhook"
API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}/setWebhook"


@pytest.fixture
def configured_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = get_settings().model_copy(
        update={
            "telegram_bot_token": BOT_TOKEN,
            "telegram_webhook_secret": SECRET,
        },
    )

    monkeypatch.setattr(
        telegram_set_webhook,
        "get_settings",
        lambda: settings,
    )


@pytest.fixture
def fake_http(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[Mock, Mock]:
    response = Mock()
    response.json.return_value = {"ok": True, "result": True}

    client = MagicMock()
    client.__enter__.return_value.post.return_value = response

    constructor = Mock(return_value=client)

    monkeypatch.setattr(
        telegram_set_webhook.httpx,
        "Client",
        constructor,
    )

    return constructor, client.__enter__.return_value.post


def test_set_webhook_success(
    configured_settings: None,
    fake_http: tuple[Mock, Mock],
) -> None:
    constructor, post = fake_http

    assert telegram_set_webhook.set_webhook(WEBHOOK_URL) is True

    constructor.assert_called_once_with(
        timeout=telegram_set_webhook.TELEGRAM_TIMEOUT_SECONDS,
    )

    post.assert_called_once_with(
        API_URL,
        json={
            "url": WEBHOOK_URL,
            "secret_token": SECRET,
        },
    )


@pytest.mark.parametrize(
    ("token", "secret"),
    [
        ("", SECRET),
        (BOT_TOKEN, ""),
        (BOT_TOKEN, "invalid secret!"),
        (BOT_TOKEN, "x" * 257),
    ],
)
def test_invalid_configuration(
    monkeypatch: pytest.MonkeyPatch,
    fake_http: tuple[Mock, Mock],
    token: str,
    secret: str,
) -> None:
    constructor, _ = fake_http

    settings = get_settings().model_copy(
        update={
            "telegram_bot_token": token,
            "telegram_webhook_secret": secret,
        },
    )

    monkeypatch.setattr(
        telegram_set_webhook,
        "get_settings",
        lambda: settings,
    )

    assert telegram_set_webhook.set_webhook(WEBHOOK_URL) is False

    constructor.assert_not_called()


@pytest.mark.parametrize(
    "failure",
    ["timeout", "connection-error", "http-status-error"],
)
def test_http_failure_does_not_leak_secrets(
    configured_settings: None,
    fake_http: tuple[Mock, Mock],
    caplog: pytest.LogCaptureFixture,
    failure: str,
) -> None:
    _, post = fake_http

    sensitive_message = f"{API_URL} {SECRET}"

    if failure == "timeout":
        post.side_effect = httpx.ReadTimeout(sensitive_message)
    elif failure == "connection-error":
        post.side_effect = httpx.ConnectError(sensitive_message)
    else:
        request = httpx.Request("POST", API_URL)
        response = httpx.Response(500, request=request)

        post.return_value.raise_for_status.side_effect = httpx.HTTPStatusError(
            sensitive_message,
            request=request,
            response=response,
        )

    with caplog.at_level("ERROR"):
        assert telegram_set_webhook.set_webhook(WEBHOOK_URL) is False

    assert BOT_TOKEN not in caplog.text
    assert SECRET not in caplog.text
    assert API_URL not in caplog.text

    if failure == "http-status-error":
        assert "HTTP status 500" in caplog.text


@pytest.mark.parametrize(
    "payload",
    [
        {"ok": False},
        {},
        [],
        None,
    ],
)
def test_invalid_api_response(
    configured_settings: None,
    fake_http: tuple[Mock, Mock],
    payload: object,
) -> None:
    _, post = fake_http
    post.return_value.json.return_value = payload

    assert telegram_set_webhook.set_webhook(WEBHOOK_URL) is False


def test_invalid_json(
    configured_settings: None,
    fake_http: tuple[Mock, Mock],
    caplog: pytest.LogCaptureFixture,
) -> None:
    _, post = fake_http

    post.return_value.json.side_effect = ValueError(
        f"{BOT_TOKEN} {SECRET}",
    )

    assert telegram_set_webhook.set_webhook(WEBHOOK_URL) is False
    assert BOT_TOKEN not in caplog.text
    assert SECRET not in caplog.text


@pytest.mark.parametrize(
    ("success", "exit_code"),
    [(True, 0), (False, 1)],
)
def test_main_exit_code(
    monkeypatch: pytest.MonkeyPatch,
    success: bool,
    exit_code: int,
) -> None:
    register = Mock(return_value=success)

    monkeypatch.setattr(
        telegram_set_webhook,
        "set_webhook",
        register,
    )

    monkeypatch.setattr(
        "sys.argv",
        ["telegram_set_webhook", WEBHOOK_URL],
    )

    assert telegram_set_webhook.main() == exit_code
    register.assert_called_once_with(WEBHOOK_URL)
