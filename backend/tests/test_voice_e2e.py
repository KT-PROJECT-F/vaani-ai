import base64
from unittest.mock import AsyncMock, Mock
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from groq import APITimeoutError
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.models import ChatSession
from app.voice.stt import Transcript

VOICE_URL = "/api/v1/voice"


def test_voice_two_turns_reuse_session(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
    fake_stt: AsyncMock,
    fake_tts: Mock,
) -> None:
    fake_stt.side_effect = [
        Transcript(
            text="I need a plumber",
            language="en",
            provider="groq-whisper",
            confidence=0.92,
        ),
        Transcript(
            text="Vijayawada",
            language="en",
            provider="groq-whisper",
            confidence=0.95,
        ),
    ]

    first_response = client.post(
        VOICE_URL,
        files={"file": ("turn1.webm", b"first-audio", "audio/webm")},
    )

    assert first_response.status_code == 200
    first = first_response.json()

    session_id = UUID(first["session_id"])

    assert first["transcript"] == "I need a plumber"
    assert first["stt_language"] == "en"
    assert first["stt_confidence"] == 0.92
    assert first["stt_provider"] == "groq-whisper"
    assert first["language"] == "en"
    assert first["request"]["service"] == "plumber"
    assert first["request"]["city"] is None
    assert first["reply"]
    assert first["reply_audio_base64"] is not None

    second_response = client.post(
        VOICE_URL,
        files={"file": ("turn2.webm", b"second-audio", "audio/webm")},
        data={"session_id": str(session_id)},
    )

    assert second_response.status_code == 200
    second = second_response.json()

    assert second["session_id"] == first["session_id"]
    assert second["transcript"] == "Vijayawada"
    assert second["stt_language"] == "en"
    assert second["stt_confidence"] == 0.95
    assert second["stt_provider"] == "groq-whisper"
    assert second["language"] == "en"
    assert second["request"]["city"] == "Vijayawada"
    assert second["reply"]
    assert second["reply_audio_base64"] is not None

    for body in (first, second):
        assert base64.b64decode(body["reply_audio_base64"]) == b"fake-audio"
        assert set(body["timings_ms"]) == {"stt", "agent", "tts", "total"}

    with db_session_factory() as db:
        sessions = db.scalars(select(ChatSession)).all()

        assert len(sessions) == 1
        assert sessions[0].id == session_id
        assert sessions[0].language == "en"

    assert fake_stt.await_count == 2
    assert fake_tts.call_count == 2


@pytest.mark.parametrize(
    "text, language, voice_setting, script_start, script_end",
    [
        (
            "నాకు హైదరాబాద్‌లో plumber కావాలి",
            "te",
            "tts_voice_te",
            0x0C00,
            0x0C7F,
        ),
        (
            "मुझे Hyderabad में plumber चाहिए",
            "hi",
            "tts_voice_hi",
            0x0900,
            0x097F,
        ),
    ],
)
def test_voice_multilingual_reply_and_tts_voice(
    client: TestClient,
    fake_stt: AsyncMock,
    fake_tts: Mock,
    text: str,
    language: str,
    voice_setting: str,
    script_start: int,
    script_end: int,
) -> None:
    fake_stt.return_value = Transcript(
        text=text,
        language=language,
        provider="groq-whisper",
        confidence=0.94,
    )

    response = client.post(
        VOICE_URL,
        files={"file": ("test.webm", b"fake-audio", "audio/webm")},
    )

    assert response.status_code == 200

    body = response.json()

    assert body["transcript"] == text
    assert body["language"] == language
    assert body["stt_language"] == language
    assert body["stt_confidence"] == 0.94
    assert body["stt_provider"] == "groq-whisper"
    assert body["request"]["service"] == "plumber"
    assert body["request"]["city"] == "Hyderabad"
    assert body["reply"]

    assert any(script_start <= ord(char) <= script_end for char in body["reply"])

    assert base64.b64decode(body["reply_audio_base64"]) == b"fake-audio"

    expected_voice = getattr(get_settings(), voice_setting)

    fake_stt.assert_awaited_once()
    fake_tts.assert_called_once_with(
        body["reply"],
        expected_voice,
    )


def test_voice_stt_timeout_returns_503(
    client: TestClient,
    fake_stt: AsyncMock,
    fake_tts: Mock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    fake_stt.side_effect = APITimeoutError(request=httpx.Request("POST", "https://example.com"))

    response = client.post(
        VOICE_URL,
        files={"file": ("test.webm", b"fake-audio", "audio/webm")},
    )

    assert response.status_code == 503
    assert response.json() == {"detail": "No speech-to-text provider available. Set GROQ_API_KEY."}
    assert "Traceback" not in response.text
    assert "Groq Whisper timed out" in caplog.text

    fake_stt.assert_awaited_once()
    fake_tts.assert_not_called()


def test_voice_tts_timeout_preserves_text_reply(
    client: TestClient,
    fake_stt: AsyncMock,
    fake_tts: Mock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    fake_tts.return_value.stream.side_effect = TimeoutError("Simulated TTS timeout")

    response = client.post(
        VOICE_URL,
        files={"file": ("test.webm", b"fake-audio", "audio/webm")},
    )

    assert response.status_code == 200

    body = response.json()

    assert body["reply"]
    assert body["transcript"] == "I need a plumber in Vijayawada"
    assert body["language"] == "en"
    assert body["reply_audio_base64"] is None
    assert body["session_id"]
    assert "TTS synthesis timed out" in caplog.text

    fake_stt.assert_awaited_once()
    fake_tts.assert_called_once_with(
        body["reply"],
        get_settings().tts_voice_en,
    )


def test_voice_empty_transcript_returns_422(
    client: TestClient,
    fake_stt: AsyncMock,
    fake_tts: Mock,
) -> None:
    fake_stt.return_value = Transcript(
        text="",
        language="en",
        provider="groq-whisper",
        confidence=None,
    )

    response = client.post(
        VOICE_URL,
        files={"file": ("test.webm", b"fake-audio", "audio/webm")},
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "Could not hear anything. Try again."}

    fake_stt.assert_awaited_once()
    fake_tts.assert_not_called()


def test_voice_unknown_session_returns_404(
    client: TestClient,
    fake_stt: AsyncMock,
    fake_tts: Mock,
) -> None:
    response = client.post(
        VOICE_URL,
        files={"file": ("test.webm", b"fake-audio", "audio/webm")},
        data={"session_id": str(uuid4())},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Chat session not found"}

    fake_stt.assert_not_awaited()
    fake_tts.assert_not_called()


def test_voice_malformed_session_returns_422(
    client: TestClient,
    fake_stt: AsyncMock,
    fake_tts: Mock,
) -> None:
    response = client.post(
        VOICE_URL,
        files={"file": ("test.webm", b"fake-audio", "audio/webm")},
        data={"session_id": "not-a-valid-uuid"},
    )

    assert response.status_code == 422

    errors = response.json()["detail"]

    assert any(
        error["loc"] == ["body", "session_id"] and error["type"] == "uuid_parsing"
        for error in errors
    )

    fake_stt.assert_not_awaited()
    fake_tts.assert_not_called()
