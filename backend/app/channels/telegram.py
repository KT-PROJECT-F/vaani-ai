"""Telegram channel webhook for text messages, voice notes and photos."""

import logging
import secrets
from typing import Any
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException
from psycopg import Error as PostgresError
from psycopg_pool import PoolTimeout
from starlette.concurrency import run_in_threadpool

from app.agent.graph import run_agent
from app.channels.telegram_session import get_or_create_telegram_session
from app.core.config import get_settings
from app.llm.vision import diagnose_photo
from app.voice.stt import STTUnavailableError, transcribe

logger = logging.getLogger(__name__)

# Telegram API URLs contain the bot token.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

router = APIRouter(prefix="/telegram", tags=["telegram"])

TELEGRAM_TIMEOUT_SECONDS = 10.0
TELEGRAM_MAX_MESSAGE_LENGTH = 4096
WELCOME_MESSAGE = (
    "Welcome to Vaani AI! How can I help you today? "
    "Tell me what service you need.\n\n"
    "Use /new to start a fresh conversation."
)
SESSION_RESET_FAILED_MESSAGE = (
    "Could not start a new conversation because "
    "conversation storage is temporarily unavailable. "
    "Please try /new again later."
)


class FileTooLargeError(RuntimeError):
    """Telegram file exceeds the configured size limit."""


class AudioTooLargeError(FileTooLargeError):
    """Telegram voice note exceeds the configured audio size limit."""


async def _run_agent(
    text: str,
    session_id: UUID | None = None,
) -> str | None:
    """Run the agent, falling back to stateless execution on storage failure."""
    try:
        try:
            state = await run_in_threadpool(
                run_agent,
                text,
                session_id,
            )
        except (PostgresError, PoolTimeout) as exc:
            if session_id is None:
                raise

            logger.warning(
                "Telegram conversation storage failed (%s); retrying without a session",
                type(exc).__name__,
            )

            state = await run_in_threadpool(
                run_agent,
                text,
                None,
            )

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


async def _download_file(
    token: str,
    file_id: str,
    max_bytes: int,
    file_kind: str,
) -> bytes | None:
    """Resolve a Telegram file ID and download bounded file data."""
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

            if isinstance(file_size, int) and file_size > max_bytes:
                raise FileTooLargeError

            download_url = f"https://api.telegram.org/file/bot{token}/{file_path}"

            audio = bytearray()

            async with client.stream("GET", download_url) as download:
                download.raise_for_status()

                content_length = download.headers.get("content-length")

                if content_length and content_length.isdigit() and int(content_length) > max_bytes:
                    raise FileTooLargeError

                async for chunk in download.aiter_bytes():
                    if len(audio) + len(chunk) > max_bytes:
                        raise FileTooLargeError

                    audio.extend(chunk)

            return bytes(audio)

    except httpx.TimeoutException:
        logger.warning("Telegram %s file request timed out", file_kind)
    except httpx.HTTPError:
        logger.warning("Telegram %s file request failed", file_kind)
    except ValueError:
        logger.warning("Telegram getFile returned invalid JSON")

    return None


async def _download_voice(
    token: str,
    file_id: str,
    max_audio_bytes: int,
) -> bytes | None:
    """Download a bounded Telegram voice note."""
    try:
        return await _download_file(
            token,
            file_id,
            max_audio_bytes,
            "voice",
        )
    except FileTooLargeError as exc:
        raise AudioTooLargeError from exc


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
    session_id: UUID | None = None,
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

    reply = await _run_agent(transcript.text, session_id)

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


async def _handle_photo(
    photos: list[Any],
    caption: str,
    chat_id: int,
) -> None:
    """Diagnose a Telegram photo and send the result."""
    settings = get_settings()
    token = settings.telegram_bot_token

    if not token:
        logger.warning("Telegram bot token is not configured; skipping photo")
        return

    max_image_bytes = settings.max_image_mb * 1024 * 1024

    valid_photos = [
        photo
        for photo in photos
        if isinstance(photo, dict)
        and isinstance(photo.get("file_id"), str)
        and photo["file_id"].strip()
        and isinstance(photo.get("file_size"), int)
        and photo["file_size"] > 0
    ]

    if not valid_photos:
        logger.warning("Ignoring Telegram photo without valid file metadata")
        return

    allowed_photos = [photo for photo in valid_photos if photo["file_size"] <= max_image_bytes]

    if not allowed_photos:
        logger.warning("Telegram photo exceeds image size limit")
        await _send_message(token, chat_id, "Image file too large.")
        return

    selected_photo = max(
        allowed_photos,
        key=lambda photo: photo["file_size"],
    )

    try:
        image = await _download_file(
            token,
            selected_photo["file_id"],
            max_image_bytes,
            "photo",
        )
    except FileTooLargeError:
        logger.warning("Telegram photo exceeds image size limit")
        await _send_message(token, chat_id, "Image file too large.")
        return

    if not image:
        logger.warning("Telegram photo download failed or returned empty data")
        await _send_message(
            token,
            chat_id,
            "Could not download the photo. Try again.",
        )
        return

    try:
        diagnosis = await run_in_threadpool(
            diagnose_photo,
            image,
            "image/jpeg",
            note=caption,
        )
    except Exception as exc:
        logger.warning(
            "Telegram photo diagnosis failed (%s)",
            type(exc).__name__,
        )
        diagnosis = None

    if diagnosis is None:
        logger.warning("Telegram photo diagnosis returned no result")
        await _send_message(
            token,
            chat_id,
            "Could not read the photo, describe the problem in text.",
        )
        return

    reply = f"Service: {diagnosis.service.replace('_', ' ')}\nProblem: {diagnosis.problem}"

    if diagnosis.hazard:
        reply = f"WARNING: Stay away. Switch off power or gas if safe to do so.\n\n{reply}"

    await _send_message(
        token,
        chat_id,
        reply[:TELEGRAM_MAX_MESSAGE_LENGTH],
    )


def verify_webhook_secret(
    secret_token: str | None = Header(
        default=None,
        alias="X-Telegram-Bot-Api-Secret-Token",
    ),
) -> None:
    """Reject unauthorized Telegram webhook requests."""
    settings = get_settings()
    expected_secret = settings.telegram_webhook_secret

    if not expected_secret:
        if settings.app_env == "development":
            return

        logger.warning("Telegram webhook rejected: TELEGRAM_WEBHOOK_SECRET is not configured")
        raise HTTPException(status_code=403, detail="Forbidden")

    if not secret_token or not secrets.compare_digest(
        secret_token.encode("utf-8"),
        expected_secret.encode("utf-8"),
    ):
        raise HTTPException(status_code=403, detail="Forbidden")


@router.post(
    "/webhook",
    dependencies=[Depends(verify_webhook_secret)],
    responses={403: {"description": "Forbidden"}},
)
async def telegram_webhook(update: dict[str, Any]) -> dict[str, bool]:
    """Process Telegram text messages, voice notes and photos."""
    message = update.get("message")

    if not isinstance(message, dict):
        logger.info("Ignoring unsupported Telegram update")
        return {"ok": True}

    text = message.get("text")
    voice = message.get("voice")
    photos = message.get("photo")
    caption = message.get("caption", "")

    has_text = isinstance(text, str) and bool(text.strip())
    has_voice = isinstance(voice, dict)
    has_photo = isinstance(photos, list) and bool(photos)

    if not has_text and not has_voice and not has_photo:
        logger.info("Ignoring unsupported Telegram message")
        return {"ok": True}

    chat = message.get("chat")

    if not isinstance(chat, dict) or not isinstance(chat.get("id"), int):
        logger.warning("Ignoring Telegram message without a valid chat ID")
        return {"ok": True}

    chat_id = chat["id"]
    command = (
        text.strip().split()[0].split("@")[0].lower()
        if isinstance(text, str) and text.strip()
        else ""
    )
    force_new = command in ("/start", "/new")

    session_id = await run_in_threadpool(
        get_or_create_telegram_session,
        chat_id,
        force_new=force_new,
    )

    if force_new:
        token = get_settings().telegram_bot_token
        reset_reply = SESSION_RESET_FAILED_MESSAGE if session_id is None else WELCOME_MESSAGE

        await _send_message(token, chat_id, reset_reply)
        return {"ok": True}

    if isinstance(photos, list) and photos:
        await _handle_photo(
            photos,
            caption if isinstance(caption, str) else "",
            chat_id,
        )
        return {"ok": True}

    if isinstance(voice, dict):
        await _handle_voice(voice, chat_id, session_id)
        return {"ok": True}

    if not isinstance(text, str):
        return {"ok": True}

    reply = await _run_agent(text, session_id)

    if reply is None:
        return {"ok": True}

    token = get_settings().telegram_bot_token
    await _send_message(token, chat_id, reply)

    return {"ok": True}
