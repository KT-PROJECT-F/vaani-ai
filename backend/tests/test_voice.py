from unittest.mock import AsyncMock, Mock

import edge_tts
import pytest
from fastapi.testclient import TestClient

from app.agent.schemas import ServiceRequest
from app.api.v1 import voice as voice_module
from app.core.config import get_settings
from app.voice.stt import Transcript
from app.voice.tts import synthesize, voice_for


@pytest.mark.parametrize(
    ("language", "setting"),
    [
        ("te", "tts_voice_te"),
        ("hi", "tts_voice_hi"),
        ("en", "tts_voice_en"),
        ("mixed", "tts_voice_en"),
    ],
)
def test_voice_for(language: str, setting: str) -> None:
    assert voice_for(language) == getattr(get_settings(), setting)


@pytest.mark.parametrize(
    ("text", "setting"),
    [
        ("మీకు ఇంటి పనుల కోసం మంచి plumber కావాలా?", "tts_voice_te"),
        ("क्या आपको घर के लिए plumber चाहिए?", "tts_voice_hi"),
        ("Need a plumber for my home", "tts_voice_en"),
        ("meeku plumber kavali", "tts_voice_en"),
        ("మీa", "tts_voice_te"),
        ("అa", "tts_voice_en"),
        ("", "tts_voice_en"),
        ("   \n\t  ", "tts_voice_en"),
    ],
)
def test_voice_for_mixed_language(text: str, setting: str) -> None:
    assert voice_for("mixed", text) == getattr(get_settings(), setting)


@pytest.mark.asyncio
async def test_synthesize_returns_none_on_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def raise_error(text: str, voice: str) -> None:
        raise RuntimeError("Simulated Edge-TTS failure")

    monkeypatch.setattr(edge_tts, "Communicate", raise_error)

    assert await synthesize("Hello", "en") is None


@pytest.mark.parametrize(
    ("confidence", "language"),
    [
        (0.92, "english"),
        (0.85, "telugu"),
        (0.0, "en"),
        (1.0, "en"),
        (None, "english"),
        (None, None),
    ],
)
def test_voice_returns_stt_metadata(
    monkeypatch: pytest.MonkeyPatch,
    client: TestClient,
    confidence: float | None,
    language: str | None,
) -> None:
    mock_stt = AsyncMock(
        return_value=Transcript(
            text="Need an electrician in Guntur",
            language=language,
            provider="groq-whisper",
            confidence=confidence,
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

    response = client.post(
        "/api/v1/voice",
        files={"file": ("test.webm", b"fake-audio", "audio/webm")},
    )

    assert response.status_code == 200

    body = response.json()

    assert body["stt_confidence"] == confidence
    assert body["stt_language"] == language
    assert body["stt_provider"] == "groq-whisper"
    assert body["language"] == "en"

    if confidence is not None:
        assert 0.0 <= body["stt_confidence"] <= 1.0

    mock_stt.assert_awaited_once()
    mock_agent.assert_called_once()
    mock_tts.assert_awaited_once()
