import asyncio
from collections.abc import AsyncIterator
from typing import Any

import edge_tts
import pytest

import app.voice.tts as tts_module
from app.core.config import get_settings


@pytest.mark.asyncio
async def test_synthesize_returns_none_on_timeout(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    settings = get_settings().model_copy(update={"tts_timeout_seconds": 0.01})

    monkeypatch.setattr(
        tts_module,
        "get_settings",
        lambda: settings,
    )

    class FakeCommunicate:
        def __init__(self, text: str, voice: str) -> None:
            self.text = text
            self.voice = voice

        async def stream(self) -> AsyncIterator[dict[str, Any]]:
            await asyncio.sleep(0.1)
            yield {"type": "audio", "data": b"fake-audio"}

    monkeypatch.setattr(edge_tts, "Communicate", FakeCommunicate)

    result = await tts_module.synthesize("Hello", "en")

    assert result is None
    assert "TTS synthesis timed out" in caplog.text


@pytest.mark.asyncio
async def test_synthesize_returns_audio_when_stream_is_fast(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = get_settings().model_copy(update={"tts_timeout_seconds": 1.0})

    monkeypatch.setattr(
        tts_module,
        "get_settings",
        lambda: settings,
    )

    class FakeCommunicate:
        def __init__(self, text: str, voice: str) -> None:
            self.text = text
            self.voice = voice

        async def stream(self) -> AsyncIterator[dict[str, Any]]:
            yield {"type": "audio", "data": b"fake-audio"}

    monkeypatch.setattr(edge_tts, "Communicate", FakeCommunicate)

    result = await tts_module.synthesize("Hello", "en")

    assert result == b"fake-audio"
