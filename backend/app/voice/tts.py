"""Text to speech with Edge-TTS (free). Returns MP3 bytes, or None if TTS fails.

TODO (Pair 1): Track audio caching for repeated phrases separately.
"""

import asyncio
import logging
import unicodedata

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def voice_for(language: str, text: str = "") -> str:
    s = get_settings()

    if language == "te":
        return s.tts_voice_te

    if language == "hi":
        return s.tts_voice_hi

    if language == "mixed":
        letters = [char for char in text if unicodedata.category(char)[0] in {"L", "M"}]
        total = len(letters)

        if total:
            telugu = sum(0x0C00 <= ord(char) <= 0x0C7F for char in letters)
            devanagari = sum(0x0900 <= ord(char) <= 0x097F for char in letters)

            if telugu > total / 2:
                return s.tts_voice_te

            if devanagari > total / 2:
                return s.tts_voice_hi

    return s.tts_voice_en


async def synthesize(text: str, language: str) -> bytes | None:
    settings = get_settings()

    try:
        import edge_tts

        communicate = edge_tts.Communicate(text, voice_for(language, text))

        async def collect_audio() -> bytes | None:
            audio = bytearray()

            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio.extend(chunk["data"])

            return bytes(audio) or None

        return await asyncio.wait_for(
            collect_audio(),
            timeout=settings.tts_timeout_seconds,
        )
    except TimeoutError:
        logger.warning(
            "TTS synthesis timed out after %s seconds, replying with text only",
            settings.tts_timeout_seconds,
        )
        return None
    except Exception:
        logger.exception("TTS failed, replying with text only")
        return None
