"""Telegram channel webhook for text messages and voice notes."""

import logging
from typing import Any

import httpx
from fastapi import APIRouter
from starlette.concurrency import run_in_threadpool

from app.agent.graph import run_agent
from app.core.config import get_settings
from app.voice.stt import STTUnavailableError, transcribe

logger = logging.getLogger(__name__)

# Telegram API URLs contain the bot token.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

router = APIRouter(prefix="/telegram", tags=["telegram"])

TELEGRAM_TIMEOUT_SECONDS = 10.0
TELEGRAM_MAX_MESSAGE_LENGTH = 4096


class AudioTooLargeError(RuntimeError):
    """Telegram voice note exceeds the configured audio size limit."""


async def _run_agent(text: str) -> str | None:
    """Run the agent and return its reply, or None on failure."""
    try:
        state = await run_in_threadpool(run_agent, text)
        reply: str = state["reply"]
        return reply
    except Exception as exc:
        logger.error(
            "Telegram agent execution failed (%s)",
            type(exc).__name__,
        )
        return None


async def _send_message(
    token: str,
    chat_id: int,
    text: str,
) -> None:
    """Send a text reply without exposing the bot token in logs."""
    if not token:
        logger.warning("Telegram bot token is not configured; skipping reply")
        return

    url = f"https://api.telegram.org/bot{token}/sendMessage"

    try:
        async with httpx.AsyncClient(
            timeout=TELEGRAM_TIMEOUT_SECONDS,
        ) as client:
            response = await client.post(
                url,
                json={
                    "chat_id": chat_id,
                    "text": text,
                },
            )
            response.raise_for_status()
    except httpx.TimeoutException:
        logger.warning("Telegram sendMessage timed out")
    except httpx.HTTPError:
        logger.warning("Telegram sendMessage failed")


async def _download_voice(
    token: str,
    file_id: str,
    max_audio_bytes: int,
) -> bytes | None:
    """Resolve a Telegram file ID and download bounded audio data."""
    get_file_url = f"https://api.telegram.org/bot{token}/getFile"

    try:
        async with httpx.AsyncClient(
            timeout=TELEGRAM_TIMEOUT_SECONDS,
        ) as client:
            response = await client.get(
                get_file_url,
                params={"file_id": file_id},
            )
            response.raise_for_status()

            payload = response.json()

            if not isinstance(payload, dict) or not payload.get("ok"):
                logger.warning("Telegram getFile returned an invalid response")
                return None

            result = payload.get("result")

            if not isinstance(result, dict):
                logger.warning("Telegram getFile result is missing")
                return None

            file_path = result.get("file_path")

            if not isinstance(file_path, str) or not file_path.strip():
                logger.warning("Telegram getFile path is missing")
                return None

            file_size = result.get("file_size")

            if isinstance(file_size, int) and file_size > max_audio_bytes:
                raise AudioTooLargeError

            download_url = f"https://api.telegram.org/file/bot{token}/{file_path}"

            audio = bytearray()

            async with client.stream("GET", download_url) as download:
                download.raise_for_status()

                content_length = download.headers.get("content-length")

                if (
                    content_length
                    and content_length.isdigit()
                    and int(content_length) > max_audio_bytes
                ):
                    raise AudioTooLargeError

                async for chunk in download.aiter_bytes():
                    if len(audio) + len(chunk) > max_audio_bytes:
                        raise AudioTooLargeError

                    audio.extend(chunk)

            return bytes(audio)

    except httpx.TimeoutException:
        logger.warning("Telegram voice file request timed out")
    except httpx.HTTPError:
        logger.warning("Telegram voice file request failed")
    except ValueError:
        logger.warning("Telegram getFile returned invalid JSON")

    return None


def _format_voice_reply(transcript: str, reply: str) -> str:
    """Keep the transcript and answer within Telegram's message limit."""
    prefix = "Transcript: "
    separator = "\n\nAnswer: "
    available = TELEGRAM_MAX_MESSAGE_LENGTH - len(prefix) - len(separator)

    if len(transcript) + len(reply) <= available:
        return f"{prefix}{transcript}{separator}{reply}"

    transcript_limit = min(len(transcript), available // 2)
    reply_limit = available - transcript_limit

    if len(reply) < reply_limit:
        transcript_limit = available - len(reply)

    if len(transcript) > transcript_limit:
        transcript = transcript[: transcript_limit - 3] + "..."

    if len(reply) > reply_limit:
        reply = reply[: reply_limit - 3] + "..."

    return f"{prefix}{transcript}{separator}{reply}"


async def _handle_voice(
    voice: dict[str, Any],
    chat_id: int,
) -> None:
    """Transcribe a Telegram voice note and send the agent's reply."""
    settings = get_settings()
    token = settings.telegram_bot_token

    if not token:
        logger.warning("Telegram bot token is not configured; skipping voice")
        return

    file_id = voice.get("file_id")

    if not isinstance(file_id, str) or not file_id.strip():
        logger.warning("Ignoring Telegram voice without a valid file ID")
        return

    max_audio_bytes = settings.max_audio_mb * 1024 * 1024
    file_size = voice.get("file_size")

    if isinstance(file_size, int) and file_size > max_audio_bytes:
        logger.warning("Telegram voice note exceeds audio size limit")
        await _send_message(token, chat_id, "Audio file too large.")
        return

    try:
        audio = await _download_voice(
            token,
            file_id,
            max_audio_bytes,
        )
    except AudioTooLargeError:
        logger.warning("Telegram voice note exceeds audio size limit")
        await _send_message(token, chat_id, "Audio file too large.")
        return

    if audio is None:
        await _send_message(
            token,
            chat_id,
            "Could not download the voice note. Try again.",
        )
        return

    if not audio:
        logger.warning("Telegram voice audio is empty")
        await _send_message(
            token,
            chat_id,
            "Could not hear anything, try again",
        )
        return

    try:
        transcript = await transcribe(audio, "voice.ogg")
    except STTUnavailableError:
        logger.warning("Telegram speech-to-text unavailable")
        await _send_message(
            token,
            chat_id,
            "Speech-to-text is temporarily unavailable. Try again.",
        )
        return
    except Exception as exc:
        logger.error(
            "Telegram voice transcription failed (%s)",
            type(exc).__name__,
        )
        await _send_message(
            token,
            chat_id,
            "Could not transcribe the voice note. Try again.",
        )
        return

    if not transcript.text.strip():
        logger.warning("Telegram voice transcript is empty")
        await _send_message(
            token,
            chat_id,
            "Could not hear anything, try again",
        )
        return

    reply = await _run_agent(transcript.text)

    if reply is None:
        await _send_message(
            token,
            chat_id,
            "Could not process your voice note. Try again.",
        )
        return

    await _send_message(
        token,
        chat_id,
        _format_voice_reply(transcript.text, reply),
    )


@router.post("/webhook")
async def telegram_webhook(update: dict[str, Any]) -> dict[str, bool]:
    """Process Telegram text messages and voice notes."""
    message = update.get("message")

    if not isinstance(message, dict):
        logger.info("Ignoring unsupported Telegram update")
        return {"ok": True}

    text = message.get("text")
    voice = message.get("voice")

    has_text = isinstance(text, str) and bool(text.strip())
    has_voice = isinstance(voice, dict)

    if not has_text and not has_voice:
        logger.info("Ignoring unsupported Telegram message")
        return {"ok": True}

    chat = message.get("chat")

    if not isinstance(chat, dict) or not isinstance(chat.get("id"), int):
        logger.warning("Ignoring Telegram message without a valid chat ID")
        return {"ok": True}

    chat_id = chat["id"]

    if isinstance(voice, dict):
        await _handle_voice(voice, chat_id)
        return {"ok": True}

    # Narrow the text type for mypy after the voice path returns.
    if not isinstance(text, str):
        return {"ok": True}

    reply = await _run_agent(text)

    if reply is None:
        return {"ok": True}

    token = get_settings().telegram_bot_token
    await _send_message(token, chat_id, reply)

    return {"ok": True}
