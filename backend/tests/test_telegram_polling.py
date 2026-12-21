"""Tests for Telegram long polling."""

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.channels import telegram_polling as polling


def make_response(
    updates: list,
    status_code: int = 200,
) -> httpx.Response:
    """Build a mocked Telegram API response."""
    return httpx.Response(
        status_code,
        json={"ok": True, "result": updates},
    )


@pytest.mark.asyncio
async def test_poll_once_processes_updates_in_order() -> None:
    updates = [
        {"update_id": 10, "message": {"text": "Hello"}},
        {"update_id": 11, "message": {"text": "Hi"}},
    ]

    client = AsyncMock()
    client.get.return_value = make_response(updates)

    with patch.object(polling, "telegram_webhook", new_callable=AsyncMock) as handler:
        offset, backoff = await polling.poll_once(client, "test-token", 10, 4)

    assert offset == 12
    assert backoff == 1
    assert handler.await_count == 2
    assert handler.await_args_list[0].args == (updates[0],)
    assert handler.await_args_list[1].args == (updates[1],)

    client.get.assert_awaited_once_with(
        "https://api.telegram.org/bottest-token/getUpdates",
        params={"offset": 10, "timeout": 30},
    )


@pytest.mark.asyncio
async def test_duplicate_update_is_skipped() -> None:
    client = AsyncMock()
    client.get.return_value = make_response([{"update_id": 9}, {"update_id": 10}])

    with patch.object(polling, "telegram_webhook", new_callable=AsyncMock) as handler:
        offset, _ = await polling.poll_once(client, "test-token", 10, 1)

    assert offset == 11
    handler.assert_awaited_once_with({"update_id": 10})


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error",
    [
        httpx.ConnectError("Network failure"),
        httpx.ReadTimeout("Request timed out"),
    ],
)
async def test_network_errors(
    error: httpx.HTTPError,
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = AsyncMock()
    client.get.side_effect = error

    with patch.object(polling.asyncio, "sleep", new_callable=AsyncMock) as sleep:
        offset, backoff = await polling.poll_once(client, "test-token", 10, 1)

    assert offset == 10
    assert backoff == 2
    sleep.assert_awaited_once_with(1)
    assert "Telegram polling failed" in caplog.text


@pytest.mark.asyncio
async def test_http_500_backoff_and_reset() -> None:
    client = AsyncMock()
    client.get.return_value = make_response([], 500)

    offset = 10
    backoff = 1

    with patch.object(polling.asyncio, "sleep", new_callable=AsyncMock) as sleep:
        for expected in [2, 4, 8, 16, 30, 30]:
            offset, backoff = await polling.poll_once(client, "test-token", offset, backoff)
            assert backoff == expected
            assert offset == 10

        delays = [call.args[0] for call in sleep.await_args_list]
        assert delays == [1, 2, 4, 8, 16, 30]

        client.get.return_value = make_response([])

        offset, backoff = await polling.poll_once(client, "test-token", offset, backoff)

    assert offset == 10
    assert backoff == 1


@pytest.mark.asyncio
async def test_failed_update_does_not_stop_next_update(
    caplog: pytest.LogCaptureFixture,
) -> None:
    updates = [{"update_id": 10}, {"update_id": 11}]

    client = AsyncMock()
    client.get.return_value = make_response(updates)

    with patch.object(polling, "telegram_webhook", new_callable=AsyncMock) as handler:
        handler.side_effect = [
            RuntimeError("Handler failed"),
            {"ok": True},
        ]

        offset, backoff = await polling.poll_once(client, "test-token", 10, 1)

    assert handler.await_count == 2
    assert offset == 12
    assert backoff == 1
    assert "Telegram update 10 failed" in caplog.text


@pytest.mark.asyncio
async def test_empty_token_exits_without_http_calls(
    caplog: pytest.LogCaptureFixture,
) -> None:
    settings = MagicMock()
    settings.telegram_bot_token = ""

    with (
        patch.object(polling, "get_settings", return_value=settings),
        patch.object(polling.httpx, "AsyncClient") as client,
    ):
        await polling.run_polling()

    client.assert_not_called()
    assert "Telegram bot token is not configured" in caplog.text


@pytest.mark.asyncio
async def test_token_never_appears_in_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    token = "secret-test-token-123"
    client = AsyncMock()
    client.get.side_effect = httpx.ConnectError(f"https://api.telegram.org/bot{token}/getUpdates")

    with patch.object(polling.asyncio, "sleep", new_callable=AsyncMock):
        await polling.poll_once(client, token, 0, 1)

    assert token not in caplog.text
    assert "Telegram polling failed" in caplog.text


@pytest.mark.asyncio
async def test_delete_webhook_called_once() -> None:
    settings = MagicMock()
    settings.telegram_bot_token = "test-token"

    client = AsyncMock()
    client.post.return_value = httpx.Response(
        200,
        json={"ok": True},
        request=httpx.Request("POST", "https://api.telegram.org"),
    )

    with (
        patch.object(polling, "get_settings", return_value=settings),
        patch.object(polling.httpx, "AsyncClient") as factory,
        patch.object(polling, "poll_once", new_callable=AsyncMock) as poll,
    ):
        factory.return_value.__aenter__.return_value = client
        poll.side_effect = [(12, 1), RuntimeError("Stop test")]

        with pytest.raises(RuntimeError, match="Stop test"):
            await polling.run_polling()

    client.post.assert_awaited_once_with("https://api.telegram.org/bottest-token/deleteWebhook")
    factory.assert_called_once_with(timeout=40.0)
    assert poll.await_count == 2
    assert poll.await_args_list[1].args == (client, "test-token", 12, 1)
