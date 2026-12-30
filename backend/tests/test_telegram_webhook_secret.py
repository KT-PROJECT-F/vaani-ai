"""Tests for Telegram webhook secret authentication."""

import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.channels import telegram
from app.core.config import get_settings

WEBHOOK_URL = "/telegram/webhook"
SECRET = "test-webhook-secret"
HEADER = "X-Telegram-Bot-Api-Secret-Token"


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(telegram.router)
    return TestClient(app)


@pytest.mark.parametrize(
    ("environment", "secret", "header", "expected_status"),
    [
        ("development", "", None, 200),
        ("production", "", None, 403),
        ("production", "", SECRET, 403),
        ("prod", "", None, 403),
        ("staging", "", None, 403),
        ("prodution", "", None, 403),
        ("", "", None, 403),
        ("staging", SECRET, SECRET, 200),
        ("staging", SECRET, "wrong-secret", 403),
        ("development", SECRET, None, 403),
        ("development", SECRET, "wrong-secret", 403),
        ("development", SECRET, SECRET, 200),
        ("production", SECRET, None, 403),
        ("production", SECRET, "wrong-secret", 403),
        ("production", SECRET, SECRET, 200),
        ("production", SECRET, "", 403),
    ],
)
def test_webhook_secret_validation(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    environment: str,
    secret: str,
    header: str | None,
    expected_status: int,
) -> None:
    settings = get_settings().model_copy(
        update={
            "app_env": environment,
            "telegram_webhook_secret": secret,
        },
    )

    monkeypatch.setattr(
        telegram,
        "get_settings",
        lambda: settings,
    )

    headers = {HEADER: header} if header is not None else {}

    response = client.post(
        WEBHOOK_URL,
        json={"update_id": 1},
        headers=headers,
    )

    assert response.status_code == expected_status

    if expected_status == 200:
        assert response.json() == {"ok": True}
    else:
        assert response.json() == {"detail": "Forbidden"}


def test_webhook_secret_not_logged(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    settings = get_settings().model_copy(
        update={
            "app_env": "production",
            "telegram_webhook_secret": SECRET,
        },
    )

    monkeypatch.setattr(
        telegram,
        "get_settings",
        lambda: settings,
    )

    wrong_secret = "incorrect-private-secret"

    with caplog.at_level("DEBUG"):
        response = client.post(
            WEBHOOK_URL,
            json={"update_id": 1},
            headers={HEADER: wrong_secret},
        )

    assert response.status_code == 403
    assert SECRET not in caplog.text
    assert wrong_secret not in caplog.text
    assert SECRET not in response.text
    assert wrong_secret not in response.text


def test_direct_handler_call_does_not_require_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = get_settings().model_copy(
        update={
            "app_env": "production",
            "telegram_webhook_secret": SECRET,
        },
    )

    monkeypatch.setattr(
        telegram,
        "get_settings",
        lambda: settings,
    )

    result = asyncio.run(
        telegram.telegram_webhook({"update_id": 1}),
    )

    assert result == {"ok": True}


@pytest.mark.parametrize("header", [None, "wrong-secret"])
def test_unauthorized_request_does_not_run_agent(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    header: str | None,
) -> None:
    settings = get_settings().model_copy(
        update={
            "app_env": "production",
            "telegram_webhook_secret": SECRET,
        },
    )

    monkeypatch.setattr(
        telegram,
        "get_settings",
        lambda: settings,
    )

    agent = Mock()
    session = Mock()
    send_message = AsyncMock()

    monkeypatch.setattr(telegram, "run_agent", agent)
    monkeypatch.setattr(
        telegram,
        "get_or_create_telegram_session",
        session,
    )
    monkeypatch.setattr(telegram, "_send_message", send_message)

    headers = {HEADER: header} if header is not None else {}

    response = client.post(
        WEBHOOK_URL,
        json={
            "update_id": 1,
            "message": {
                "message_id": 1,
                "chat": {"id": 12345},
                "text": "I need a plumber",
            },
        },
        headers=headers,
    )

    assert response.status_code == 403
    agent.assert_not_called()
    session.assert_not_called()
    send_message.assert_not_awaited()


def test_missing_secret_logs_warning(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    settings = get_settings().model_copy(
        update={
            "app_env": "production",
            "telegram_webhook_secret": "",
        },
    )

    monkeypatch.setattr(
        telegram,
        "get_settings",
        lambda: settings,
    )

    with caplog.at_level("WARNING"):
        response = client.post(
            WEBHOOK_URL,
            json={"update_id": 1},
        )

    assert response.status_code == 403
    assert "TELEGRAM_WEBHOOK_SECRET is not configured" in caplog.text
