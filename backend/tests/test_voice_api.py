import logging
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.agent.schemas import ServiceRequest
from app.api.v1 import chat as chat_module
from app.api.v1 import voice as voice_module
from app.core.config import Settings
from app.db.models import ChatSession
from app.voice.stt import Transcript


@pytest.mark.parametrize(
    "content_type",
    ["audio/webm", "video/webm", "video/webm; codecs=opus"],
)
def test_voice_returns_latency_timings(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    content_type: str,
) -> None:
    mock_stt = AsyncMock(
        return_value=Transcript(
            text="Need an electrician in Guntur",
            language="en",
            provider="groq-whisper",
        )
    )

    mock_agent = Mock(
        return_value={
            "reply": "I can help you find an electrician.",
            "language": "en",
            "request": ServiceRequest(
                service="electrician",
                city="Guntur",
            ),
            "safety_steps": [],
        }
    )

    mock_tts = AsyncMock(return_value=b"fake-audio")

    monkeypatch.setattr(voice_module, "transcribe", mock_stt)
    monkeypatch.setattr(voice_module, "run_agent", mock_agent)
    monkeypatch.setattr(voice_module, "synthesize", mock_tts)

    with caplog.at_level(logging.INFO, logger="app.api.v1.voice"):
        response = client.post(
            "/api/v1/voice",
            files={"file": ("test.webm", b"fake-audio", content_type)},
        )

    assert response.status_code == 200

    body = response.json()
    timings = body["timings_ms"]

    assert set(timings) == {"stt", "agent", "tts", "total"}

    for value in timings.values():
        assert isinstance(value, (int, float))
        assert value >= 0

    assert timings["total"] >= max(timings["stt"], timings["agent"], timings["tts"])

    assert body["stt_provider"] == "groq-whisper"
    assert body["transcript"] == "Need an electrician in Guntur"
    assert body["reply_audio_base64"] is not None
    assert body["session_id"] is not None

    session_id = UUID(body["session_id"])
    with db_session_factory() as db:
        chat_session = db.get(ChatSession, session_id)

    assert chat_session is not None
    assert chat_session.language == "en"

    mock_stt.assert_awaited_once()
    mock_agent.assert_called_once()
    mock_tts.assert_awaited_once()

    record = next(
        record
        for record in caplog.records
        if record.name == "app.api.v1.voice" and "Voice latency" in record.getMessage()
    )

    assert record.stt_provider == "groq-whisper"
    assert record.stt_ms == timings["stt"]
    assert record.agent_ms == timings["agent"]
    assert record.tts_ms == timings["tts"]
    assert record.total_ms == timings["total"]

    mock_chat_agent = Mock(
        return_value={
            "reply": "I can help you find an electrician.",
            "language": "en",
            "request": ServiceRequest(
                service="electrician",
                city="Guntur",
            ),
            "safety_steps": [],
        }
    )
    monkeypatch.setattr(chat_module, "run_agent", mock_chat_agent)

    resend_response = client.post(
        "/api/v1/chat",
        json={
            "message": "Need an electrician in Guntur",
            "session_id": body["session_id"],
        },
    )

    assert resend_response.status_code == 200
    assert resend_response.json()["session_id"] == body["session_id"]
    mock_chat_agent.assert_called_once_with("Need an electrician in Guntur")


def test_voice_rejects_non_audio_before_transcription(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_stt = AsyncMock()
    monkeypatch.setattr(voice_module, "transcribe", mock_stt)

    response = client.post(
        "/api/v1/voice",
        files={"file": ("notes.txt", b"not audio", "text/plain")},
    )

    assert response.status_code == 415
    assert response.json() == {"detail": "Unsupported audio file type"}
    mock_stt.assert_not_awaited()


def test_voice_uses_configured_upload_limit(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_stt = AsyncMock()
    monkeypatch.setattr(voice_module, "transcribe", mock_stt)
    monkeypatch.setattr(
        voice_module,
        "get_settings",
        lambda: Settings(max_audio_mb=1),
    )

    response = client.post(
        "/api/v1/voice",
        files={"file": ("large.webm", b"a" * (1024 * 1024 + 1), "audio/webm")},
    )

    assert response.status_code == 413
    assert response.json() == {"detail": "Audio file too large"}
    mock_stt.assert_not_awaited()


def test_voice_rejects_empty_audio(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_stt = AsyncMock()
    monkeypatch.setattr(voice_module, "transcribe", mock_stt)

    response = client.post(
        "/api/v1/voice",
        files={"file": ("empty.webm", b"", "audio/webm")},
    )

    assert response.status_code == 400
    assert response.json() == {"detail": "Empty audio file"}
    mock_stt.assert_not_awaited()
