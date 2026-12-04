import math
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.voice.stt import (
    Transcript,
    _calculate_confidence,
    _groq_transcribe,
    _local_transcribe,
)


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
