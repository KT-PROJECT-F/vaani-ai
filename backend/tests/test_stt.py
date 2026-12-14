import math
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from groq import APITimeoutError

from app.core.config import Settings
from app.voice import stt
from app.voice.stt import (
    Transcript,
    _calculate_confidence,
    _groq_transcribe,
    _local_transcribe,
)


@pytest.fixture(autouse=True)
def reset_local_model(monkeypatch):
    monkeypatch.setattr(stt, "_local_model", None)


def test_transcript_default_confidence():
    result = Transcript(
        text="Hello",
        language="en",
        provider="test",
    )

    assert result.confidence is None


def test_calculate_confidence():
    logprobs = [-0.2, -0.5]
    expected = (math.exp(-0.2) + math.exp(-0.5)) / 2

    assert _calculate_confidence(logprobs) == pytest.approx(expected)


def test_confidence_empty_segments():
    assert _calculate_confidence([]) is None


def test_confidence_very_low_logprob():
    confidence = _calculate_confidence([-1000.0])

    assert confidence is not None
    assert 0.0 <= confidence <= 1.0
    assert confidence == pytest.approx(0.0)


def test_confidence_upper_bound():
    assert _calculate_confidence([0.0, 1.0]) == 1.0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "segments, expected",
    [
        (
            [{"avg_logprob": -0.2}, {"avg_logprob": -0.5}],
            (math.exp(-0.2) + math.exp(-0.5)) / 2,
        ),
        (
            [SimpleNamespace(avg_logprob=-0.5)],
            math.exp(-0.5),
        ),
        ([], None),
        ([{"avg_logprob": -1000.0}], 0.0),
        ([{}], None),
        (None, None),
    ],
)
async def test_groq_confidence(monkeypatch, segments, expected):
    response = SimpleNamespace(
        text="I need an electrician",
        language="en",
        segments=segments,
    )

    client = MagicMock()
    client.audio.transcriptions.create = AsyncMock(return_value=response)

    monkeypatch.setattr(
        "groq.AsyncGroq",
        MagicMock(return_value=client),
    )

    result = await _groq_transcribe(b"fake audio", "test.wav")

    assert result.text == "I need an electrician"
    assert result.language == "en"
    assert result.provider == "groq-whisper"

    if expected is None:
        assert result.confidence is None
    else:
        assert result.confidence == pytest.approx(expected)


@pytest.mark.parametrize(
    "logprobs, expected",
    [
        (
            [-0.2, -0.5],
            (math.exp(-0.2) + math.exp(-0.5)) / 2,
        ),
        ([], None),
        ([-1000.0], 0.0),
    ],
)
def test_local_confidence(monkeypatch, logprobs, expected):
    segments = [SimpleNamespace(text="Hello", avg_logprob=value) for value in logprobs]

    model = MagicMock()
    model.transcribe.return_value = (
        iter(segments),
        SimpleNamespace(language="en"),
    )

    fake_module = SimpleNamespace(WhisperModel=MagicMock(return_value=model))

    monkeypatch.setitem(sys.modules, "faster_whisper", fake_module)

    result = _local_transcribe(b"fake audio", "test.wav")

    assert result.text == " ".join("Hello" for _ in logprobs)
    assert result.language == "en"
    assert result.provider == "faster-whisper"

    if expected is None:
        assert result.confidence is None
    else:
        assert result.confidence == pytest.approx(expected)


def test_local_model_reused(monkeypatch):
    model = MagicMock()
    model.transcribe.return_value = (
        [],
        SimpleNamespace(language="en"),
    )

    constructor = MagicMock(return_value=model)
    fake_module = SimpleNamespace(WhisperModel=constructor)

    monkeypatch.setitem(sys.modules, "faster_whisper", fake_module)

    _local_transcribe(b"first audio", "test.wav")
    _local_transcribe(b"second audio", "test.wav")

    assert constructor.call_count == 1
    assert model.transcribe.call_count == 2


def test_local_temp_file_cleanup_success(monkeypatch):
    paths = []

    def fake_transcribe(filename):
        path = Path(filename)
        paths.append(path)

        assert path.exists()
        assert path.read_bytes() == b"fake audio"
        assert path.suffix == ".wav"

        return (
            iter([SimpleNamespace(text="Hello", avg_logprob=-0.2)]),
            SimpleNamespace(language="en"),
        )

    model = MagicMock()
    model.transcribe.side_effect = fake_transcribe

    fake_module = SimpleNamespace(WhisperModel=MagicMock(return_value=model))

    monkeypatch.setitem(sys.modules, "faster_whisper", fake_module)

    result = _local_transcribe(b"fake audio", "test.wav")

    assert result.text == "Hello"
    assert len(paths) == 1
    assert not paths[0].exists()


def test_local_temp_file_cleanup_failure(monkeypatch):
    paths = []

    def fake_transcribe(filename):
        path = Path(filename)
        paths.append(path)

        assert path.exists()
        raise RuntimeError("Transcription failed")

    model = MagicMock()
    model.transcribe.side_effect = fake_transcribe

    fake_module = SimpleNamespace(WhisperModel=MagicMock(return_value=model))

    monkeypatch.setitem(sys.modules, "faster_whisper", fake_module)

    with pytest.raises(RuntimeError, match="Transcription failed"):
        _local_transcribe(b"fake audio", "test.wav")

    assert len(paths) == 1
    assert not paths[0].exists()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "language, expected",
    [
        ("telugu", "te"),
        ("hindi", "hi"),
        ("english", "en"),
        ("te", "te"),
        ("hi", "hi"),
        ("en", "en"),
        ("ur", "ur"),
        (" TELUGU ", "te"),
        ("unknown", None),
        ("", None),
        (None, None),
    ],
)
async def test_groq_language_normalization(monkeypatch, language, expected):
    response = SimpleNamespace(
        text="Hello",
        language=language,
        segments=[],
    )

    client = MagicMock()
    client.audio.transcriptions.create = AsyncMock(return_value=response)

    monkeypatch.setattr(
        "groq.AsyncGroq",
        MagicMock(return_value=client),
    )

    result = await _groq_transcribe(b"fake audio", "test.wav")

    assert result.language == expected
    assert result.provider == "groq-whisper"


@pytest.mark.parametrize(
    "language, expected",
    [
        ("telugu", "te"),
        ("hindi", "hi"),
        ("english", "en"),
        ("te", "te"),
        ("hi", "hi"),
        ("en", "en"),
        ("ur", "ur"),
        (" TE ", "te"),
        ("unknown", None),
        ("", None),
        (None, None),
    ],
)
def test_local_language_normalization(monkeypatch, language, expected):
    model = MagicMock()
    model.transcribe.return_value = (
        iter(
            [
                SimpleNamespace(
                    text="Hello",
                    avg_logprob=-0.2,
                )
            ]
        ),
        SimpleNamespace(language=language),
    )

    fake_module = SimpleNamespace(WhisperModel=MagicMock(return_value=model))

    monkeypatch.setitem(sys.modules, "faster_whisper", fake_module)

    result = _local_transcribe(b"fake audio", "test.wav")

    assert result.language == expected
    assert result.provider == "faster-whisper"


@pytest.mark.asyncio
async def test_groq_missing_language(monkeypatch):
    response = SimpleNamespace(
        text="Hello",
        segments=[],
    )

    client = MagicMock()
    client.audio.transcriptions.create = AsyncMock(return_value=response)

    monkeypatch.setattr(
        "groq.AsyncGroq",
        MagicMock(return_value=client),
    )

    result = await _groq_transcribe(b"fake audio", "test.wav")

    assert result.language is None


def test_local_missing_language(monkeypatch):
    model = MagicMock()
    model.transcribe.return_value = (
        [],
        SimpleNamespace(),
    )

    fake_module = SimpleNamespace(WhisperModel=MagicMock(return_value=model))

    monkeypatch.setitem(sys.modules, "faster_whisper", fake_module)

    result = _local_transcribe(b"fake audio", "test.wav")

    assert result.language is None


def test_stt_timeout_setting(monkeypatch):

    monkeypatch.delenv("STT_TIMEOUT_SECONDS", raising=False)
    assert Settings(_env_file=None).stt_timeout_seconds == 8.0

    monkeypatch.setenv("STT_TIMEOUT_SECONDS", "5.5")
    assert Settings(_env_file=None).stt_timeout_seconds == 5.5


@pytest.mark.asyncio
async def test_groq_timeout_configuration(monkeypatch):
    settings = SimpleNamespace(
        groq_api_key="test-key",
        groq_whisper_model="whisper-large-v3",
        stt_timeout_seconds=5.5,
    )

    monkeypatch.setattr(stt, "get_settings", lambda: settings)

    response = SimpleNamespace(
        text="Hello",
        language="en",
        segments=[],
    )

    client = MagicMock()
    client.audio.transcriptions.create = AsyncMock(return_value=response)

    constructor = MagicMock(return_value=client)

    monkeypatch.setattr("groq.AsyncGroq", constructor)

    result = await _groq_transcribe(b"fake audio", "test.wav")

    constructor.assert_called_once_with(
        api_key="test-key",
        timeout=5.5,
        max_retries=0,
    )

    client.audio.transcriptions.create.assert_awaited_once()

    assert result.text == "Hello"
    assert result.provider == "groq-whisper"


@pytest.mark.asyncio
async def test_groq_timeout_uses_local_fallback(monkeypatch, caplog):
    settings = SimpleNamespace(
        groq_api_key="test-key",
        stt_timeout_seconds=8.0,
        enable_local_fallbacks=True,
    )

    monkeypatch.setattr(stt, "get_settings", lambda: settings)

    groq_mock = AsyncMock(
        side_effect=APITimeoutError(request=httpx.Request("POST", "https://example.com"))
    )

    monkeypatch.setattr(stt, "_groq_transcribe", groq_mock)

    local_mock = MagicMock(
        return_value=Transcript(
            text="Hello",
            language="en",
            provider="faster-whisper",
        )
    )

    monkeypatch.setattr(stt, "_local_transcribe", local_mock)

    result = await stt.transcribe(b"fake audio", "test.wav")

    assert result.text == "Hello"
    assert result.language == "en"
    assert result.provider == "faster-whisper"

    groq_mock.assert_awaited_once_with(b"fake audio", "test.wav")
    local_mock.assert_called_once_with(b"fake audio", "test.wav")

    assert "Groq Whisper timed out" in caplog.text


@pytest.mark.asyncio
async def test_groq_timeout_without_local_fallback(monkeypatch, caplog):
    settings = SimpleNamespace(
        groq_api_key="test-key",
        stt_timeout_seconds=8.0,
        enable_local_fallbacks=False,
    )

    monkeypatch.setattr(stt, "get_settings", lambda: settings)

    groq_mock = AsyncMock(
        side_effect=APITimeoutError(request=httpx.Request("POST", "https://example.com"))
    )

    monkeypatch.setattr(stt, "_groq_transcribe", groq_mock)

    local_mock = MagicMock()

    monkeypatch.setattr(stt, "_local_transcribe", local_mock)

    with pytest.raises(stt.STTUnavailableError):
        await stt.transcribe(b"fake audio", "test.wav")

    groq_mock.assert_awaited_once_with(b"fake audio", "test.wav")
    local_mock.assert_not_called()

    assert "Groq Whisper timed out" in caplog.text
