"""Run the Telegram bot locally using long polling."""

import asyncio
import logging

import httpx

from app.channels.telegram import telegram_webhook
from app.core.config import get_settings

logger = logging.getLogger(__name__)

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

POLL_TIMEOUT_SECONDS = 30
HTTP_TIMEOUT_SECONDS = 40.0
INITIAL_BACKOFF_SECONDS = 1
MAX_BACKOFF_SECONDS = 30


async def poll_once(
    client: httpx.AsyncClient,
    token: str,
    offset: int,
    backoff: int,
) -> tuple[int, int]:
    """Fetch and process one batch of Telegram updates."""
    url = f"https://api.telegram.org/bot{token}/getUpdates"

    try:
        response = await client.get(
            url,
            params={
                "offset": offset,
                "timeout": POLL_TIMEOUT_SECONDS,
            },
        )

        if response.status_code != 200:
            logger.warning(
                "Telegram getUpdates returned HTTP %s",
                response.status_code,
            )
            raise ValueError("Unexpected HTTP status")

        payload = response.json()

        if (
            not isinstance(payload, dict)
            or not payload.get("ok")
            or not isinstance(payload.get("result"), list)
        ):
            raise ValueError("Invalid Telegram response")

    except (httpx.HTTPError, ValueError) as exc:
        logger.warning(
            "Telegram polling failed (%s); retrying in %s seconds",
            type(exc).__name__,
            backoff,
        )
        await asyncio.sleep(backoff)
        return offset, min(backoff * 2, MAX_BACKOFF_SECONDS)

    for update in payload["result"]:
        if not isinstance(update, dict):
            logger.warning("Ignoring invalid Telegram update")
            continue

        update_id = update.get("update_id")

        if not isinstance(update_id, int):
            logger.warning("Telegram update has no valid update ID")
            continue

        if update_id < offset:
            continue

        try:
            await telegram_webhook(update)
            logger.info("Handled Telegram update %s", update_id)
        except Exception as exc:
            logger.error(
                "Telegram update %s failed (%s)",
                update_id,
                type(exc).__name__,
            )
        finally:
            offset = max(offset, update_id + 1)

    return offset, INITIAL_BACKOFF_SECONDS


async def run_polling() -> None:
    """Start Telegram long polling."""
    token = get_settings().telegram_bot_token

    if not token or not token.strip():
        logger.error("Telegram bot token is not configured")
        return

    offset = 0
    backoff = INITIAL_BACKOFF_SECONDS

    async with httpx.AsyncClient(
        timeout=HTTP_TIMEOUT_SECONDS,
    ) as client:
        try:
            response = await client.post(f"https://api.telegram.org/bot{token}/deleteWebhook")
            response.raise_for_status()

            payload = response.json()

            if not isinstance(payload, dict) or not payload.get("ok"):
                raise ValueError("Webhook deletion failed")

        except (httpx.HTTPError, ValueError) as exc:
            logger.error(
                "Telegram deleteWebhook failed (%s)",
                type(exc).__name__,
            )
            return

        logger.info("Telegram webhook removed")
        logger.info("Telegram long polling started")

        while True:
            offset, backoff = await poll_once(
                client,
                token,
                offset,
                backoff,
            )


def main() -> None:
    """Run polling until interrupted."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    try:
        asyncio.run(run_polling())
    except KeyboardInterrupt:
        logger.info("Telegram polling stopped")


if __name__ == "__main__":
    main()
