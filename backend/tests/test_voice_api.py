import logging
from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.agent.schemas import ServiceRequest
from app.api.v1 import voice as voice_module
from app.core.config import Settings
from app.db.models import ChatSession
from app.voice.stt import Transcript


def patch_voice_pipeline(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[AsyncMock, Mock, AsyncMock]:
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

    return mock_stt, mock_agent, mock_tts


def test_voice_creates_session(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_stt, mock_agent, mock_tts = patch_voice_pipeline(monkeypatch)

    response = client.post(
        "/api/v1/voice",
        files={"file": ("test.webm", b"fake-audio", "audio/webm")},
    )

    assert response.status_code == 200
    session_id = UUID(response.json()["session_id"])
    mock_agent.assert_called_once_with("Need an electrician in Guntur", session_id)

    with db_session_factory() as db:
        chat_session = db.get(ChatSession, session_id)

        assert chat_session is not None
        assert chat_session.language == "en"
        assert chat_session.created_at is not None
        assert chat_session.last_seen_at is not None

    mock_stt.assert_awaited_once()
    mock_agent.assert_called_once()
    mock_tts.assert_awaited_once()


def test_voice_reuses_session_and_updates_last_seen(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_stt, mock_agent, mock_tts = patch_voice_pipeline(monkeypatch)
    session_id = uuid4()
    original_last_seen = datetime(2020, 1, 1, tzinfo=UTC)

    with db_session_factory() as db:
        db.add(
            ChatSession(
                id=session_id,
                created_at=original_last_seen,
                last_seen_at=original_last_seen,
                language="en",
            )
        )
        db.commit()

    response = client.post(
        "/api/v1/voice",
        files={"file": ("test.webm", b"fake-audio", "audio/webm")},
        data={"session_id": str(session_id)},
    )

    assert response.status_code == 200
    assert response.json()["session_id"] == str(session_id)
    mock_agent.assert_called_once_with("Need an electrician in Guntur", session_id)

    with db_session_factory() as db:
        chat_session = db.get(ChatSession, session_id)

        assert chat_session is not None
        assert chat_session.last_seen_at is not None
        last_seen_at = chat_session.last_seen_at
        if last_seen_at.tzinfo is None:
            last_seen_at = last_seen_at.replace(tzinfo=UTC)
        assert last_seen_at > original_last_seen

    mock_stt.assert_awaited_once()
    mock_agent.assert_called_once()
    mock_tts.assert_awaited_once()


def test_voice_unknown_session_returns_404(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_stt, mock_agent, mock_tts = patch_voice_pipeline(monkeypatch)

    response = client.post(
        "/api/v1/voice",
        files={"file": ("test.webm", b"fake-audio", "audio/webm")},
        data={"session_id": str(uuid4())},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Chat session not found"}
    mock_stt.assert_not_awaited()
    mock_agent.assert_not_called()
    mock_tts.assert_not_awaited()


def test_voice_invalid_session_id_returns_422(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_stt, mock_agent, mock_tts = patch_voice_pipeline(monkeypatch)

    response = client.post(
        "/api/v1/voice",
        files={"file": ("test.webm", b"fake-audio", "audio/webm")},
        data={"session_id": "not-a-valid-uuid"},
    )

    assert response.status_code == 422
    mock_stt.assert_not_awaited()
    mock_agent.assert_not_called()
    mock_tts.assert_not_awaited()


@pytest.mark.parametrize(
    "content_type",
    ["audio/webm", "video/webm", "video/webm; codecs=opus"],
)
def test_voice_returns_latency_timings(
    client: TestClient,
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
