"""Tests for the Telegram text message webhook."""

import logging
from functools import lru_cache
from unittest.mock import ANY, AsyncMock, Mock
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import MemorySaver
from psycopg import OperationalError
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

import app.agent.graph as graph_module
from app.agent.graph import build_graph
from app.agent.nodes.clarify import clarify_question
from app.agent.schemas import PhotoDiagnosis
from app.channels import telegram, telegram_session
from app.core.config import get_settings
from app.db.models import ChatSession
from app.voice.stt import STTUnavailableError, Transcript

WEBHOOK_URL = "/telegram/webhook"
BOT_TOKEN = "test-telegram-token"
CHAT_ID = 123456789
MESSAGE = "I need a plumber in Vijayawada"
REPLY = "I can help you find a plumber in Vijayawada."


@pytest.fixture(autouse=True)
def use_test_database(
    monkeypatch: pytest.MonkeyPatch,
    db_session_factory: sessionmaker[Session],
) -> None:
    monkeypatch.setattr(
        telegram_session,
        "get_session_factory",
        lambda: db_session_factory,
    )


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

    fake_agent.assert_called_once_with(MESSAGE, ANY)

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

    fake_agent.assert_called_once_with(MESSAGE, ANY)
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

    fake_agent.assert_called_once_with(MESSAGE, ANY)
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

    fake_agent.assert_called_once_with(MESSAGE, ANY)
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


VOICE_FILE_ID = "voice-file-123"
VOICE_FILE_PATH = "voice/file_123.oga"
VOICE_AUDIO = b"mock-ogg-audio"
VOICE_TRANSCRIPT = "I need a plumber in Hyderabad"

GET_FILE_URL = f"https://api.telegram.org/bot{BOT_TOKEN}/getFile"
DOWNLOAD_URL = f"https://api.telegram.org/file/bot{BOT_TOKEN}/{VOICE_FILE_PATH}"
SEND_MESSAGE_URL = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"


@pytest.fixture
def voice_update() -> dict:
    return {
        "update_id": 1003,
        "message": {
            "message_id": 2,
            "chat": {"id": CHAT_ID},
            "voice": {
                "file_id": VOICE_FILE_ID,
                "duration": 5,
                "mime_type": "audio/ogg",
                "file_size": len(VOICE_AUDIO),
            },
        },
    }


@pytest.fixture
def fake_transcribe(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    transcribe_mock = AsyncMock(
        return_value=Transcript(
            text=VOICE_TRANSCRIPT,
            language="en",
            provider="groq-whisper",
            confidence=0.95,
        )
    )
    monkeypatch.setattr(telegram, "transcribe", transcribe_mock)
    return transcribe_mock


@pytest.fixture
def fake_voice_http(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[Mock, AsyncMock, Mock, AsyncMock]:
    get_response = Mock()
    get_response.raise_for_status.return_value = None
    get_response.json.return_value = {
        "ok": True,
        "result": {
            "file_id": VOICE_FILE_ID,
            "file_path": VOICE_FILE_PATH,
            "file_size": len(VOICE_AUDIO),
        },
    }

    download_response = Mock()
    download_response.raise_for_status.return_value = None
    download_response.headers = {
        "content-length": str(len(VOICE_AUDIO)),
    }

    async def audio_chunks():
        yield VOICE_AUDIO

    download_response.aiter_bytes.side_effect = audio_chunks

    stream_context = AsyncMock()
    stream_context.__aenter__.return_value = download_response

    send_response = Mock()
    send_response.raise_for_status.return_value = None

    http_client = AsyncMock()
    http_client.get.return_value = get_response
    http_client.post.return_value = send_response
    http_client.stream = Mock(return_value=stream_context)

    context_manager = AsyncMock()
    context_manager.__aenter__.return_value = http_client

    constructor = Mock(return_value=context_manager)

    monkeypatch.setattr(
        telegram.httpx,
        "AsyncClient",
        constructor,
    )

    return (
        constructor,
        http_client.get,
        http_client.stream,
        http_client.post,
    )


def test_voice_update_sends_transcript_and_reply(
    client: TestClient,
    voice_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_transcribe: AsyncMock,
    fake_voice_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
) -> None:
    _, get, stream, post = fake_voice_http

    response = client.post(WEBHOOK_URL, json=voice_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}

    get.assert_awaited_once_with(
        GET_FILE_URL,
        params={"file_id": VOICE_FILE_ID},
    )

    stream.assert_called_once_with(
        "GET",
        DOWNLOAD_URL,
    )

    fake_transcribe.assert_awaited_once_with(
        VOICE_AUDIO,
        "voice.ogg",
    )

    fake_agent.assert_called_once_with(VOICE_TRANSCRIPT, ANY)

    post.assert_awaited_once_with(
        SEND_MESSAGE_URL,
        json={
            "chat_id": CHAT_ID,
            "text": (f"Transcript: {VOICE_TRANSCRIPT}\n\nAnswer: {REPLY}"),
        },
    )


@pytest.mark.parametrize(
    "size_source",
    ["update", "getFile"],
)
def test_oversized_voice_is_not_downloaded(
    client: TestClient,
    voice_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_transcribe: AsyncMock,
    fake_voice_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
    caplog: pytest.LogCaptureFixture,
    size_source: str,
) -> None:
    _, get, stream, post = fake_voice_http

    oversized = get_settings().max_audio_mb * 1024 * 1024 + 1

    if size_source == "update":
        voice_update["message"]["voice"]["file_size"] = oversized
    else:
        get.return_value.json.return_value["result"]["file_size"] = oversized

    with caplog.at_level(logging.WARNING):
        response = client.post(WEBHOOK_URL, json=voice_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "exceeds audio size limit" in caplog.text

    if size_source == "update":
        get.assert_not_awaited()
    else:
        get.assert_awaited_once()

    stream.assert_not_called()
    fake_transcribe.assert_not_awaited()
    fake_agent.assert_not_called()

    post.assert_awaited_once_with(
        SEND_MESSAGE_URL,
        json={
            "chat_id": CHAT_ID,
            "text": "Audio file too large.",
        },
    )


@pytest.mark.parametrize("transcript_text", ["", "   "])
def test_empty_voice_transcript(
    client: TestClient,
    voice_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_transcribe: AsyncMock,
    fake_voice_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
    transcript_text: str,
) -> None:
    _, _, _, post = fake_voice_http

    fake_transcribe.return_value = Transcript(
        text=transcript_text,
        language=None,
        provider="groq-whisper",
    )

    response = client.post(WEBHOOK_URL, json=voice_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}

    fake_transcribe.assert_awaited_once()
    fake_agent.assert_not_called()

    post.assert_awaited_once_with(
        SEND_MESSAGE_URL,
        json={
            "chat_id": CHAT_ID,
            "text": "Could not hear anything, try again",
        },
    )


def test_voice_stt_unavailable_returns_ok(
    client: TestClient,
    voice_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_transcribe: AsyncMock,
    fake_voice_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
    caplog: pytest.LogCaptureFixture,
) -> None:
    _, _, _, post = fake_voice_http

    fake_transcribe.side_effect = STTUnavailableError("STT provider unavailable")

    with caplog.at_level(logging.WARNING):
        response = client.post(WEBHOOK_URL, json=voice_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "Telegram speech-to-text unavailable" in caplog.text

    fake_agent.assert_not_called()

    post.assert_awaited_once_with(
        SEND_MESSAGE_URL,
        json={
            "chat_id": CHAT_ID,
            "text": ("Speech-to-text is temporarily unavailable. Try again."),
        },
    )


@pytest.mark.parametrize(
    "failure",
    ["api-error", "http-error", "timeout", "invalid-json", "missing-path"],
)
def test_get_file_failure_returns_ok(
    client: TestClient,
    voice_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_transcribe: AsyncMock,
    fake_voice_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
    caplog: pytest.LogCaptureFixture,
    failure: str,
) -> None:
    _, get, stream, post = fake_voice_http

    if failure == "api-error":
        get.return_value.json.return_value = {"ok": False}
    elif failure == "http-error":
        get.return_value = httpx.Response(
            500,
            request=httpx.Request("GET", GET_FILE_URL),
        )
    elif failure == "timeout":
        get.side_effect = httpx.ReadTimeout(GET_FILE_URL)
    elif failure == "invalid-json":
        get.return_value.json.side_effect = ValueError("Invalid JSON")
    elif failure == "missing-path":
        get.return_value.json.return_value = {
            "ok": True,
            "result": {},
        }

    with caplog.at_level(logging.WARNING):
        response = client.post(WEBHOOK_URL, json=voice_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "Telegram" in caplog.text

    get.assert_awaited_once()
    stream.assert_not_called()
    fake_transcribe.assert_not_awaited()
    fake_agent.assert_not_called()

    post.assert_awaited_once_with(
        SEND_MESSAGE_URL,
        json={
            "chat_id": CHAT_ID,
            "text": "Could not download the voice note. Try again.",
        },
    )

    assert BOT_TOKEN not in caplog.text
    assert GET_FILE_URL not in caplog.text
    assert DOWNLOAD_URL not in caplog.text


@pytest.mark.parametrize(
    "failure",
    ["timeout", "connection-error", "http-status-error"],
)
def test_voice_download_failure_returns_ok(
    client: TestClient,
    voice_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_transcribe: AsyncMock,
    fake_voice_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
    caplog: pytest.LogCaptureFixture,
    failure: str,
) -> None:
    _, get, stream, post = fake_voice_http

    if failure == "timeout":
        stream.return_value.__aenter__.side_effect = httpx.ReadTimeout(DOWNLOAD_URL)
    elif failure == "connection-error":
        stream.return_value.__aenter__.side_effect = httpx.ConnectError(DOWNLOAD_URL)
    else:
        stream.return_value.__aenter__.return_value = httpx.Response(
            500,
            request=httpx.Request("GET", DOWNLOAD_URL),
        )

    with caplog.at_level(logging.WARNING):
        response = client.post(WEBHOOK_URL, json=voice_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "Telegram voice file request" in caplog.text

    get.assert_awaited_once()
    stream.assert_called_once_with("GET", DOWNLOAD_URL)

    fake_transcribe.assert_not_awaited()
    fake_agent.assert_not_called()

    post.assert_awaited_once_with(
        SEND_MESSAGE_URL,
        json={
            "chat_id": CHAT_ID,
            "text": "Could not download the voice note. Try again.",
        },
    )

    assert BOT_TOKEN not in caplog.text
    assert DOWNLOAD_URL not in caplog.text


@pytest.mark.parametrize(
    "size_source",
    ["content-length", "streamed-bytes"],
)
def test_voice_download_size_limit(
    client: TestClient,
    voice_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_transcribe: AsyncMock,
    fake_voice_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
    caplog: pytest.LogCaptureFixture,
    size_source: str,
) -> None:
    _, get, stream, post = fake_voice_http

    max_bytes = get_settings().max_audio_mb * 1024 * 1024

    download = stream.return_value.__aenter__.return_value

    voice_update["message"]["voice"].pop("file_size")
    get.return_value.json.return_value["result"].pop("file_size")

    if size_source == "content-length":
        download.headers = {
            "content-length": str(max_bytes + 1),
        }
    else:
        download.headers = {}

        async def oversized_chunks():
            yield b"x" * max_bytes
            yield b"x"

        download.aiter_bytes.side_effect = oversized_chunks

    with caplog.at_level(logging.WARNING):
        response = client.post(WEBHOOK_URL, json=voice_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "exceeds audio size limit" in caplog.text

    get.assert_awaited_once()
    stream.assert_called_once()

    if size_source == "content-length":
        download.aiter_bytes.assert_not_called()

    fake_transcribe.assert_not_awaited()
    fake_agent.assert_not_called()

    post.assert_awaited_once_with(
        SEND_MESSAGE_URL,
        json={
            "chat_id": CHAT_ID,
            "text": "Audio file too large.",
        },
    )


def test_voice_missing_token_skips_http_calls(
    client: TestClient,
    voice_update: dict,
    fake_agent: Mock,
    fake_transcribe: AsyncMock,
    fake_voice_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    constructor, get, stream, post = fake_voice_http

    settings = get_settings().model_copy(update={"telegram_bot_token": ""})

    monkeypatch.setattr(
        telegram,
        "get_settings",
        lambda: settings,
    )

    with caplog.at_level(logging.WARNING):
        response = client.post(WEBHOOK_URL, json=voice_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "Telegram bot token is not configured" in caplog.text

    constructor.assert_not_called()
    get.assert_not_awaited()
    stream.assert_not_called()
    post.assert_not_awaited()

    fake_transcribe.assert_not_awaited()
    fake_agent.assert_not_called()


def test_voice_agent_failure_returns_ok(
    client: TestClient,
    voice_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_transcribe: AsyncMock,
    fake_voice_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
    caplog: pytest.LogCaptureFixture,
) -> None:
    _, _, _, post = fake_voice_http

    fake_agent.side_effect = RuntimeError(f"Agent unavailable: {DOWNLOAD_URL}")

    with caplog.at_level(logging.ERROR):
        response = client.post(WEBHOOK_URL, json=voice_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "Telegram agent execution failed (RuntimeError)" in caplog.text
    assert BOT_TOKEN not in caplog.text
    assert DOWNLOAD_URL not in caplog.text

    fake_transcribe.assert_awaited_once_with(
        VOICE_AUDIO,
        "voice.ogg",
    )

    fake_agent.assert_called_once_with(VOICE_TRANSCRIPT, ANY)
    post.assert_awaited_once_with(
        SEND_MESSAGE_URL,
        json={
            "chat_id": CHAT_ID,
            "text": "Could not process your voice note. Try again.",
        },
    )


def test_get_file_missing_result_returns_ok(
    client: TestClient,
    voice_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_transcribe: AsyncMock,
    fake_voice_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
    caplog: pytest.LogCaptureFixture,
) -> None:
    _, get, stream, post = fake_voice_http

    get.return_value.json.return_value = {"ok": True}

    with caplog.at_level(logging.WARNING):
        response = client.post(WEBHOOK_URL, json=voice_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "Telegram getFile result is missing" in caplog.text

    stream.assert_not_called()
    fake_transcribe.assert_not_awaited()
    fake_agent.assert_not_called()

    post.assert_awaited_once_with(
        SEND_MESSAGE_URL,
        json={
            "chat_id": CHAT_ID,
            "text": "Could not download the voice note. Try again.",
        },
    )

    assert BOT_TOKEN not in caplog.text
    assert DOWNLOAD_URL not in caplog.text


@pytest.mark.parametrize("file_id", [None, "", "   ", 123])
def test_invalid_voice_file_id_is_ignored(
    client: TestClient,
    voice_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_transcribe: AsyncMock,
    fake_voice_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
    caplog: pytest.LogCaptureFixture,
    file_id: str | int | None,
) -> None:
    constructor, get, stream, post = fake_voice_http

    voice_update["message"]["voice"]["file_id"] = file_id

    with caplog.at_level(logging.WARNING):
        response = client.post(WEBHOOK_URL, json=voice_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "without a valid file ID" in caplog.text

    constructor.assert_not_called()
    get.assert_not_awaited()
    stream.assert_not_called()
    post.assert_not_awaited()

    fake_transcribe.assert_not_awaited()
    fake_agent.assert_not_called()


def test_empty_voice_audio_returns_ok(
    client: TestClient,
    voice_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_transcribe: AsyncMock,
    fake_voice_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
) -> None:
    _, _, stream, post = fake_voice_http

    download = stream.return_value.__aenter__.return_value
    download.headers = {"content-length": "0"}

    async def empty_chunks():
        yield b""

    download.aiter_bytes.side_effect = empty_chunks

    response = client.post(WEBHOOK_URL, json=voice_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}

    fake_transcribe.assert_not_awaited()
    fake_agent.assert_not_called()

    post.assert_awaited_once_with(
        SEND_MESSAGE_URL,
        json={
            "chat_id": CHAT_ID,
            "text": "Could not hear anything, try again",
        },
    )


def test_unexpected_voice_transcription_failure(
    client: TestClient,
    voice_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_transcribe: AsyncMock,
    fake_voice_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
    caplog: pytest.LogCaptureFixture,
) -> None:
    _, _, _, post = fake_voice_http

    fake_transcribe.side_effect = RuntimeError(f"Audio decoding failed: {DOWNLOAD_URL}")

    with caplog.at_level(logging.ERROR):
        response = client.post(WEBHOOK_URL, json=voice_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "Telegram voice transcription failed (RuntimeError)" in caplog.text

    fake_transcribe.assert_awaited_once_with(
        VOICE_AUDIO,
        "voice.ogg",
    )

    fake_agent.assert_not_called()

    post.assert_awaited_once_with(
        SEND_MESSAGE_URL,
        json={
            "chat_id": CHAT_ID,
            "text": "Could not transcribe the voice note. Try again.",
        },
    )

    assert BOT_TOKEN not in caplog.text
    assert DOWNLOAD_URL not in caplog.text


@pytest.mark.parametrize(
    ("transcript", "reply"),
    [
        ("T" * 5000, "Short answer"),
        ("Short transcript", "A" * 5000),
        ("T" * 5000, "A" * 5000),
    ],
    ids=[
        "long-transcript",
        "long-answer",
        "both-long",
    ],
)
def test_voice_reply_respects_message_limit(
    transcript: str,
    reply: str,
) -> None:
    result = telegram._format_voice_reply(transcript, reply)

    assert len(result) <= 4096
    assert result.startswith("Transcript: ")
    assert "\n\nAnswer: " in result
    assert "..." in result


def test_voice_reply_preserves_short_message() -> None:
    result = telegram._format_voice_reply(
        "I need a plumber",
        "I can help you.",
    )

    assert result == ("Transcript: I need a plumber\n\nAnswer: I can help you.")


def test_long_voice_reply_sent_within_message_limit(
    client: TestClient,
    voice_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_transcribe: AsyncMock,
    fake_voice_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
) -> None:
    _, _, _, post = fake_voice_http

    long_transcript = "T" * 5000
    long_reply = "A" * 5000

    fake_transcribe.return_value = Transcript(
        text=long_transcript,
        language="en",
        provider="groq-whisper",
    )

    fake_agent.return_value = {"reply": long_reply}

    response = client.post(WEBHOOK_URL, json=voice_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}

    fake_agent.assert_called_once_with(long_transcript, ANY)
    post.assert_awaited_once()

    payload = post.call_args.kwargs["json"]
    message = payload["text"]

    assert payload["chat_id"] == CHAT_ID
    assert len(message) <= 4096
    assert message.startswith("Transcript: T")
    assert "\n\nAnswer: A" in message
    assert message.count("...") == 2


PHOTO_FILE_ID = "photo-large"
PHOTO_FILE_PATH = "photos/file_123.jpg"
PHOTO_IMAGE = b"mock-jpeg-image"
PHOTO_CAPTION = "Water leaking under my sink"

PHOTO_DOWNLOAD_URL = f"https://api.telegram.org/file/bot{BOT_TOKEN}/{PHOTO_FILE_PATH}"


@pytest.fixture
def photo_update() -> dict:
    return {
        "update_id": 1004,
        "message": {
            "message_id": 3,
            "chat": {"id": CHAT_ID},
            "photo": [
                {
                    "file_id": "photo-small",
                    "file_size": 100,
                },
                {
                    "file_id": PHOTO_FILE_ID,
                    "file_size": 1000,
                },
            ],
            "caption": PHOTO_CAPTION,
        },
    }


@pytest.fixture
def fake_diagnose(monkeypatch: pytest.MonkeyPatch) -> Mock:
    diagnosis = Mock(
        return_value=PhotoDiagnosis(
            service="plumber",
            problem="Water leaking from a pipe.",
            hazard=False,
            confidence=0.95,
        )
    )

    monkeypatch.setattr(telegram, "diagnose_photo", diagnosis)
    return diagnosis


@pytest.fixture
def fake_photo_http(
    fake_voice_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
) -> tuple[Mock, AsyncMock, Mock, AsyncMock]:
    constructor, get, stream, post = fake_voice_http

    get.return_value.json.return_value = {
        "ok": True,
        "result": {
            "file_id": PHOTO_FILE_ID,
            "file_path": PHOTO_FILE_PATH,
            "file_size": len(PHOTO_IMAGE),
        },
    }

    download = stream.return_value.__aenter__.return_value
    download.headers = {
        "content-length": str(len(PHOTO_IMAGE)),
    }

    async def image_chunks():
        yield PHOTO_IMAGE

    download.aiter_bytes.side_effect = image_chunks

    return constructor, get, stream, post


def test_photo_selects_largest_allowed_and_sends_diagnosis(
    client: TestClient,
    photo_update: dict,
    bot_settings: None,
    fake_diagnose: Mock,
    fake_photo_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
    fake_agent: Mock,
) -> None:
    _, get, stream, post = fake_photo_http

    oversized = get_settings().max_image_mb * 1024 * 1024 + 1

    photo_update["message"]["photo"].append(
        {
            "file_id": "photo-oversized",
            "file_size": oversized,
        }
    )

    photo_update["message"]["photo"].reverse()

    response = client.post(WEBHOOK_URL, json=photo_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}

    get.assert_awaited_once_with(
        GET_FILE_URL,
        params={"file_id": PHOTO_FILE_ID},
    )

    stream.assert_called_once_with(
        "GET",
        PHOTO_DOWNLOAD_URL,
    )

    fake_diagnose.assert_called_once_with(
        PHOTO_IMAGE,
        "image/jpeg",
        note=PHOTO_CAPTION,
    )

    fake_agent.assert_not_called()

    post.assert_awaited_once_with(
        SEND_MESSAGE_URL,
        json={
            "chat_id": CHAT_ID,
            "text": "Service: plumber\nProblem: Water leaking from a pipe.",
        },
    )


def test_all_photos_oversized_are_not_downloaded(
    client: TestClient,
    photo_update: dict,
    bot_settings: None,
    fake_diagnose: Mock,
    fake_photo_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
    caplog: pytest.LogCaptureFixture,
) -> None:
    _, get, stream, post = fake_photo_http

    oversized = get_settings().max_image_mb * 1024 * 1024 + 1

    for photo in photo_update["message"]["photo"]:
        photo["file_size"] = oversized

    with caplog.at_level(logging.WARNING):
        response = client.post(WEBHOOK_URL, json=photo_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "exceeds image size limit" in caplog.text

    get.assert_not_awaited()
    stream.assert_not_called()
    fake_diagnose.assert_not_called()

    post.assert_awaited_once_with(
        SEND_MESSAGE_URL,
        json={
            "chat_id": CHAT_ID,
            "text": "Image file too large.",
        },
    )


def test_photo_hazard_warning_is_first_line(
    client: TestClient,
    photo_update: dict,
    bot_settings: None,
    fake_diagnose: Mock,
    fake_photo_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
) -> None:
    _, _, _, post = fake_photo_http

    fake_diagnose.return_value = PhotoDiagnosis(
        service="electrician",
        problem="Exposed electrical wiring.",
        hazard=True,
        confidence=0.98,
    )

    response = client.post(WEBHOOK_URL, json=photo_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}

    post.assert_awaited_once()

    payload = post.call_args.kwargs["json"]
    message = payload["text"]
    first_line = message.splitlines()[0]

    assert payload["chat_id"] == CHAT_ID
    assert first_line.startswith("WARNING:")
    assert "Stay away" in first_line
    assert "Switch off power or gas" in first_line
    assert "Service: electrician" in message
    assert "Problem: Exposed electrical wiring." in message


@pytest.mark.parametrize(
    "failure",
    ["none", "exception", "timeout"],
)
def test_photo_diagnosis_failure_returns_ok(
    client: TestClient,
    photo_update: dict,
    bot_settings: None,
    fake_diagnose: Mock,
    fake_photo_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
    caplog: pytest.LogCaptureFixture,
    failure: str,
) -> None:
    _, _, _, post = fake_photo_http

    if failure == "none":
        fake_diagnose.return_value = None
    elif failure == "timeout":
        fake_diagnose.side_effect = TimeoutError(PHOTO_DOWNLOAD_URL)
    else:
        fake_diagnose.side_effect = RuntimeError(PHOTO_DOWNLOAD_URL)

    with caplog.at_level(logging.WARNING):
        response = client.post(WEBHOOK_URL, json=photo_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "Telegram photo diagnosis" in caplog.text

    fake_diagnose.assert_called_once()

    post.assert_awaited_once_with(
        SEND_MESSAGE_URL,
        json={
            "chat_id": CHAT_ID,
            "text": "Could not read the photo, describe the problem in text.",
        },
    )

    assert BOT_TOKEN not in caplog.text
    assert PHOTO_DOWNLOAD_URL not in caplog.text


@pytest.mark.parametrize(
    "failure",
    ["timeout", "connection-error", "http-status-error"],
)
def test_photo_download_failure_returns_ok(
    client: TestClient,
    photo_update: dict,
    bot_settings: None,
    fake_diagnose: Mock,
    fake_photo_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
    caplog: pytest.LogCaptureFixture,
    failure: str,
) -> None:
    _, get, stream, post = fake_photo_http

    if failure == "timeout":
        stream.return_value.__aenter__.side_effect = httpx.ReadTimeout(PHOTO_DOWNLOAD_URL)
    elif failure == "connection-error":
        stream.return_value.__aenter__.side_effect = httpx.ConnectError(PHOTO_DOWNLOAD_URL)
    else:
        stream.return_value.__aenter__.return_value = httpx.Response(
            500,
            request=httpx.Request("GET", PHOTO_DOWNLOAD_URL),
        )

    with caplog.at_level(logging.WARNING):
        response = client.post(WEBHOOK_URL, json=photo_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "Telegram photo file request" in caplog.text

    get.assert_awaited_once()
    stream.assert_called_once_with("GET", PHOTO_DOWNLOAD_URL)
    fake_diagnose.assert_not_called()

    post.assert_awaited_once_with(
        SEND_MESSAGE_URL,
        json={
            "chat_id": CHAT_ID,
            "text": "Could not download the photo. Try again.",
        },
    )

    assert BOT_TOKEN not in caplog.text
    assert PHOTO_DOWNLOAD_URL not in caplog.text
    assert GET_FILE_URL not in caplog.text


def test_photo_without_caption_uses_empty_note(
    client: TestClient,
    photo_update: dict,
    bot_settings: None,
    fake_diagnose: Mock,
    fake_photo_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
) -> None:
    photo_update["message"].pop("caption")

    response = client.post(WEBHOOK_URL, json=photo_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}

    fake_diagnose.assert_called_once_with(
        PHOTO_IMAGE,
        "image/jpeg",
        note="",
    )


def test_text_messages_reuse_session(
    client: TestClient,
    text_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_http: tuple[Mock, AsyncMock],
) -> None:
    text_update["message"]["text"] = "I need a plumber"

    first = client.post(WEBHOOK_URL, json=text_update)

    text_update["message"]["text"] = "Hyderabad"
    second = client.post(WEBHOOK_URL, json=text_update)

    assert first.status_code == 200
    assert second.status_code == 200
    assert fake_agent.call_count == 2

    first_args = fake_agent.call_args_list[0].args
    second_args = fake_agent.call_args_list[1].args

    assert first_args[0] == "I need a plumber"
    assert second_args[0] == "Hyderabad"
    assert isinstance(first_args[1], UUID)
    assert first_args[1] == second_args[1]

def test_telegram_preserves_actual_conversation_memory(
    client: TestClient,
    text_update: dict,
    bot_settings: None,
    fake_http: tuple[Mock, AsyncMock],
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, post = fake_http

    graph = build_graph(checkpointer=MemorySaver())
    @lru_cache
    def get_test_agent():
        return graph

    monkeypatch.setattr(
        graph_module,
        "get_agent",
        get_test_agent,
    )

    text_update["message"]["text"] = "I need a plumber"

    first = client.post(WEBHOOK_URL, json=text_update)

    assert first.status_code == 200
    assert first.json() == {"ok": True}

    with db_session_factory() as db:
        session = db.scalars(select(ChatSession)).one()
        session_id = session.id

    config = {
        "configurable": {
            "thread_id": str(session_id),
        },
    }

    first_state = graph.get_state(config).values

    assert first_state["request"].service == "plumber"
    assert first_state["reply"] == clarify_question(
        "location", "en"
    )

    text_update["update_id"] = 1002
    text_update["message"]["message_id"] = 2
    text_update["message"]["text"] = "Hyderabad"

    second = client.post(WEBHOOK_URL, json=text_update)

    assert second.status_code == 200
    assert second.json() == {"ok": True}

    second_state = graph.get_state(config).values

    assert second_state["request"].service == "plumber"
    assert second_state["request"].city == "Hyderabad"
    assert second_state["reply"] == clarify_question(
        "time_window", "en"
    )

    assert post.await_count == 2

    post.assert_awaited_with(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        json={
            "chat_id": CHAT_ID,
            "text": second_state["reply"],
        },
    )

    with db_session_factory() as db:
        sessions = db.scalars(select(ChatSession)).all()

        assert len(sessions) == 1
        assert sessions[0].id == session_id

def test_different_telegram_chats_are_isolated(
    client: TestClient,
    text_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_http: tuple[Mock, AsyncMock],
) -> None:
    first = client.post(WEBHOOK_URL, json=text_update)

    text_update["message"]["chat"]["id"] = CHAT_ID + 1
    second = client.post(WEBHOOK_URL, json=text_update)

    assert first.status_code == 200
    assert second.status_code == 200
    assert fake_agent.call_count == 2

    first_session = fake_agent.call_args_list[0].args[1]
    second_session = fake_agent.call_args_list[1].args[1]

    assert isinstance(first_session, UUID)
    assert isinstance(second_session, UUID)
    assert first_session != second_session


@pytest.mark.parametrize("command", ["/start", "/new"])
def test_reset_command_creates_new_session(
    client: TestClient,
    text_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_http: tuple[Mock, AsyncMock],
    command: str,
) -> None:
    _, post = fake_http

    first = client.post(WEBHOOK_URL, json=text_update)
    assert first.status_code == 200

    first_session = fake_agent.call_args.args[1]

    text_update["message"]["text"] = command
    reset = client.post(WEBHOOK_URL, json=text_update)

    assert reset.status_code == 200
    assert fake_agent.call_count == 1

    post.assert_awaited_with(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        json={
            "chat_id": CHAT_ID,
            "text": telegram.WELCOME_MESSAGE,
        },
    )

    text_update["message"]["text"] = "Hyderabad"
    second = client.post(WEBHOOK_URL, json=text_update)

    assert second.status_code == 200
    assert fake_agent.call_count == 2

    second_session = fake_agent.call_args.args[1]

    assert isinstance(first_session, UUID)
    assert isinstance(second_session, UUID)
    assert first_session != second_session

@pytest.mark.parametrize("command", ["/start", "/new"])
def test_reset_command_database_failure(
    command: str,
    client: TestClient,
    text_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_http: tuple[Mock, AsyncMock],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, post = fake_http

    def failing_session_factory():
        raise RuntimeError("Database unavailable")

    monkeypatch.setattr(
        "app.channels.telegram_session.get_session_factory",
        failing_session_factory,
    )

    text_update["message"]["text"] = command

    response = client.post(WEBHOOK_URL, json=text_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}

    fake_agent.assert_not_called()

    post.assert_awaited_once_with(
        SEND_MESSAGE_URL,
        json={
            "chat_id": CHAT_ID,
            "text": (
                "Could not start a new conversation because "
                "conversation storage is temporarily unavailable. "
                "Please try /new again later."
            ),
        },
    )

def test_database_failure_still_sends_reply(
    client: TestClient,
    text_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_http: tuple[Mock, AsyncMock],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    _, post = fake_http

    def unavailable_database() -> None:
        raise RuntimeError("Database unavailable")

    monkeypatch.setattr(
        telegram_session,
        "get_session_factory",
        unavailable_database,
    )

    with caplog.at_level(logging.WARNING):
        response = client.post(WEBHOOK_URL, json=text_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}

    fake_agent.assert_called_once_with(MESSAGE, None)

    post.assert_awaited_once_with(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        json={
            "chat_id": CHAT_ID,
            "text": REPLY,
        },
    )

    assert "continuing without a session" in caplog.text

def test_conversation_store_failure_still_sends_reply(
    client: TestClient,
    text_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_http: tuple[Mock, AsyncMock],
    caplog: pytest.LogCaptureFixture,
) -> None:
    _, post = fake_http

    def run_agent_with_failure(
        message: str,
        session_id: UUID | None = None,
    ) -> dict[str, str]:
        if session_id is not None:
            raise OperationalError("Conversation store unavailable")

        return {"reply": REPLY}

    fake_agent.side_effect = run_agent_with_failure

    with caplog.at_level(logging.WARNING):
        response = client.post(WEBHOOK_URL, json=text_update)

    assert response.status_code == 200
    assert response.json() == {"ok": True}

    assert fake_agent.call_count == 2

    first_args = fake_agent.call_args_list[0].args
    assert first_args[0] == MESSAGE
    assert isinstance(first_args[1], UUID)

    fake_agent.assert_called_with(MESSAGE, None)

    post.assert_awaited_once_with(
        SEND_MESSAGE_URL,
        json={
            "chat_id": CHAT_ID,
            "text": REPLY,
        },
    )

    assert "retrying without a session" in caplog.text

@pytest.mark.parametrize("voice_first", [False, True])
def test_text_and_voice_share_session(
    client: TestClient,
    text_update: dict,
    voice_update: dict,
    fake_agent: Mock,
    bot_settings: None,
    fake_transcribe: AsyncMock,
    fake_voice_http: tuple[Mock, AsyncMock, Mock, AsyncMock],
    voice_first: bool,
) -> None:
    text_update["message"]["text"] = "I need a plumber"

    fake_transcribe.return_value = Transcript(
        text="Hyderabad",
        language="en",
        provider="groq-whisper",
        confidence=0.95,
    )

    if voice_first:
        first = client.post(WEBHOOK_URL, json=voice_update)
        second = client.post(WEBHOOK_URL, json=text_update)
        expected_messages = ["Hyderabad", "I need a plumber"]
    else:
        first = client.post(WEBHOOK_URL, json=text_update)
        second = client.post(WEBHOOK_URL, json=voice_update)
        expected_messages = ["I need a plumber", "Hyderabad"]

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == {"ok": True}
    assert second.json() == {"ok": True}

    assert fake_agent.call_count == 2

    first_args = fake_agent.call_args_list[0].args
    second_args = fake_agent.call_args_list[1].args

    assert first_args[0] == expected_messages[0]
    assert second_args[0] == expected_messages[1]

    assert isinstance(first_args[1], UUID)
    assert isinstance(second_args[1], UUID)
    assert first_args[1] == second_args[1]

    fake_transcribe.assert_awaited_once_with(
        VOICE_AUDIO,
        "voice.ogg",
    )
