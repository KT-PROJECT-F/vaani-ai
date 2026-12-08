import logging
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from app.agent.schemas import ServiceRequest
from app.api.v1 import voice as voice_module
from app.main import app
from app.voice.stt import Transcript

client = TestClient(app)


def test_voice_returns_latency_timings(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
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
            files={"file": ("test.webm", b"fake-audio", "audio/webm")},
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
