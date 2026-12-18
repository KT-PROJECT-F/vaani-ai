"""Telegram channel webhook for text messages."""

import logging
from typing import Any

import httpx
from fastapi import APIRouter
from starlette.concurrency import run_in_threadpool

from app.agent.graph import run_agent
from app.core.config import get_settings

logger = logging.getLogger(__name__)

# Telegram API URLs contain the bot token.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

router = APIRouter(prefix="/telegram", tags=["telegram"])

TELEGRAM_TIMEOUT_SECONDS = 10.0


@router.post("/webhook")
async def telegram_webhook(update: dict[str, Any]) -> dict[str, bool]:
    """Process Telegram text updates and send the agent's reply."""
    message = update.get("message")

    if not isinstance(message, dict):
        logger.info("Ignoring unsupported Telegram update")
        return {"ok": True}

    text = message.get("text")

    if not isinstance(text, str) or not text.strip():
        logger.info("Ignoring non-text Telegram message")
        return {"ok": True}

    chat = message.get("chat")

    if not isinstance(chat, dict) or not isinstance(chat.get("id"), int):
        logger.warning("Ignoring Telegram message without a valid chat ID")
        return {"ok": True}

    chat_id = chat["id"]

    try:
        state = await run_in_threadpool(run_agent, text)
        reply = state["reply"]
    except Exception:
        logger.error("Telegram agent execution failed")
        return {"ok": True}

    token = get_settings().telegram_bot_token

    if not token:
        logger.warning("Telegram bot token is not configured; skipping reply")
        return {"ok": True}

    url = f"https://api.telegram.org/bot{token}/sendMessage"

    try:
        async with httpx.AsyncClient(
            timeout=TELEGRAM_TIMEOUT_SECONDS,
        ) as client:
            response = await client.post(
                url,
                json={
                    "chat_id": chat_id,
                    "text": reply,
                },
            )
            response.raise_for_status()
    except httpx.TimeoutException:
        logger.warning("Telegram sendMessage timed out")
    except httpx.HTTPError:
        logger.warning("Telegram sendMessage failed")
    return {"ok": True}
