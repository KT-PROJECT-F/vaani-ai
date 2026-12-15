"""Speech to text: Groq Whisper (free tier) -> faster-whisper (local, 16 GB laptops only)."""

import asyncio
import logging
import math
import os
import tempfile
import threading
from dataclasses import dataclass
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)
_local_model: Any = None
_local_model_lock = threading.Lock()


class STTUnavailableError(RuntimeError):
    pass


@dataclass
class Transcript:
    text: str
    language: str | None
    provider: str
    confidence: float | None = None


def _normalize_language(language: str | None) -> str | None:
    if not isinstance(language, str):
        return None

    language = language.strip().lower()

    language_map = {
        "telugu": "te",
        "hindi": "hi",
        "english": "en",
    }

    if language in language_map:
        return language_map[language]

    if len(language) == 2 and language.isascii() and language.isalpha():
        return language

    return None


def _calculate_confidence(logprobs: list[float]) -> float | None:
    if not logprobs:
        return None

    # Convert segment log probabilities to scores and average them.
    confidence = sum(math.exp(min(value, 0.0)) for value in logprobs) / len(logprobs)
    return max(0.0, min(1.0, confidence))


async def _groq_transcribe(audio: bytes, filename: str) -> Transcript:
    from groq import AsyncGroq

    s = get_settings()
    client = AsyncGroq(
        api_key=s.groq_api_key,
        timeout=s.stt_timeout_seconds,
        max_retries=0,
    )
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
        language=_normalize_language(getattr(result, "language", None)),
        provider="groq-whisper",
        confidence=_calculate_confidence(logprobs),
    )


def _get_local_model() -> Any:
    global _local_model

    with _local_model_lock:
        if _local_model is None:
            from faster_whisper import WhisperModel

            s = get_settings()
            _local_model = WhisperModel(
                s.whisper_local_model,
                device="cpu",
                compute_type="int8",
            )

        return _local_model


def _local_transcribe(audio: bytes, filename: str) -> Transcript:
    suffix = "." + filename.rsplit(".", 1)[-1] if "." in filename else ".webm"
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            suffix=suffix,
            delete=False,
        ) as f:
            temp_path = f.name
            f.write(audio)

        model = _get_local_model()
        segments, info = model.transcribe(temp_path)
        segment_list = list(segments)

        text = " ".join(seg.text for seg in segment_list).strip()
        logprobs = [seg.avg_logprob for seg in segment_list]

        return Transcript(
            text=text,
            language=_normalize_language(getattr(info, "language", None)),
            provider="faster-whisper",
            confidence=_calculate_confidence(logprobs),
        )
    finally:
        if temp_path is not None:
            os.unlink(temp_path)


async def transcribe(audio: bytes, filename: str = "audio.webm") -> Transcript:
    from groq import APITimeoutError

    s = get_settings()

    if s.groq_api_key:
        try:
            return await _groq_transcribe(audio, filename)
        except APITimeoutError:
            logger.warning(
                "Groq Whisper timed out after %.1f seconds",
                s.stt_timeout_seconds,
            )
        except Exception:
            logger.exception("Groq Whisper failed")

    if s.enable_local_fallbacks:
        return await asyncio.to_thread(_local_transcribe, audio, filename)

    raise STTUnavailableError("No speech-to-text provider available. Set GROQ_API_KEY.")
