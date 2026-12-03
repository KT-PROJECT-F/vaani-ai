"""Speech to text: Groq Whisper (free tier) -> faster-whisper (local, 16 GB laptops only)."""

import asyncio
import logging
import math
import tempfile
from dataclasses import dataclass

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class STTUnavailableError(RuntimeError):
    pass


@dataclass
class Transcript:
    text: str
    language: str | None
    provider: str
    confidence: float | None = None


def _calculate_confidence(logprobs: list[float]) -> float | None:
    if not logprobs:
        return None

    # Convert segment log probabilities to scores and average them.
    confidence = sum(math.exp(min(value, 0.0)) for value in logprobs) / len(logprobs)
    return max(0.0, min(1.0, confidence))


async def _groq_transcribe(audio: bytes, filename: str) -> Transcript:
    from groq import AsyncGroq

    s = get_settings()
    client = AsyncGroq(api_key=s.groq_api_key, timeout=30)
    result = await client.audio.transcriptions.create(
        file=(filename, audio),
        model=s.groq_whisper_model,
        response_format="verbose_json",
    )

    segments = getattr(result, "segments", None) or []
    logprobs: list[float] = []

    for segment in segments:
        if isinstance(segment, dict):
            value = segment.get("avg_logprob")
        else:
            value = getattr(segment, "avg_logprob", None)

        if isinstance(value, (int, float)):
            logprobs.append(float(value))

    return Transcript(
        text=result.text.strip(),
        language=getattr(result, "language", None),
        provider="groq-whisper",
        confidence=_calculate_confidence(logprobs),
    )


def _local_transcribe(audio: bytes, filename: str) -> Transcript:
    from faster_whisper import WhisperModel

    s = get_settings()
    suffix = "." + filename.rsplit(".", 1)[-1] if "." in filename else ".webm"
    with tempfile.NamedTemporaryFile(suffix=suffix) as f:
        f.write(audio)
        f.flush()
        model = WhisperModel(s.whisper_local_model, compute_type="int8")
        segments, info = model.transcribe(f.name)
        segment_list = list(segments)
        text = " ".join(seg.text for seg in segment_list).strip()
        logprobs = [seg.avg_logprob for seg in segment_list]
    return Transcript(
        text=text,
        language=info.language,
        provider="faster-whisper",
        confidence=_calculate_confidence(logprobs),
    )


async def transcribe(audio: bytes, filename: str = "audio.webm") -> Transcript:
    s = get_settings()
    if s.groq_api_key:
        try:
            return await _groq_transcribe(audio, filename)
        except Exception:
            logger.exception("Groq Whisper failed")
    if s.enable_local_fallbacks:
        return await asyncio.to_thread(_local_transcribe, audio, filename)
    raise STTUnavailableError("No speech-to-text provider available. Set GROQ_API_KEY.")
