"""Register the Telegram webhook with a secret token."""

import argparse
import logging
import re

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# Telegram API URLs contain the bot token.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

TELEGRAM_TIMEOUT_SECONDS = 10.0


def set_webhook(url: str) -> bool:
    """Register the webhook URL and secret with Telegram."""
    settings = get_settings()
    token = settings.telegram_bot_token
    secret = settings.telegram_webhook_secret

    if not token:
        logger.error("Telegram bot token is not configured")
        return False

    if not secret:
        logger.error("Telegram webhook secret is not configured")
        return False

    if not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", secret):
        logger.error("Telegram webhook secret has an invalid format")
        return False

    api_url = f"https://api.telegram.org/bot{token}/setWebhook"

    try:
        with httpx.Client(timeout=TELEGRAM_TIMEOUT_SECONDS) as client:
            response = client.post(
                api_url,
                json={
                    "url": url,
                    "secret_token": secret,
                },
            )
            response.raise_for_status()
            payload = response.json()

    except httpx.TimeoutException:
        logger.error("Telegram setWebhook timed out")
        return False

    except httpx.HTTPStatusError as exc:
        logger.error(
            "Telegram setWebhook failed with HTTP status %s",
            exc.response.status_code,
        )
        return False

    except httpx.HTTPError:
        logger.error("Telegram setWebhook request failed")
        return False

    except ValueError:
        logger.error("Telegram setWebhook returned invalid JSON")
        return False

    if not isinstance(payload, dict) or payload.get("ok") is not True:
        logger.error("Telegram rejected the webhook registration")
        return False

    logger.info("Telegram webhook registered successfully")
    return True


def main() -> int:
    """Run the webhook registration command."""
    parser = argparse.ArgumentParser(
        description="Register the Telegram webhook",
    )
    parser.add_argument("url", help="Public Telegram webhook URL")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)

    return 0 if set_webhook(args.url) else 1


if __name__ == "__main__":
    raise SystemExit(main())
