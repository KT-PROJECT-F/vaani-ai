import edge_tts
import pytest

from app.core.config import get_settings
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
