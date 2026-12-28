"""Gemini-powered visual diagnosis for home-service photos."""

import base64
import logging
from pathlib import Path

from langchain_core.messages import HumanMessage

from app.agent.schemas import Language, PhotoDiagnosis
from app.core.config import get_settings

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).resolve().parent.parent / "agent" / "prompts" / "vision.md"

SUPPORTED_IMAGE_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
}


def is_rate_limit_error(exc: BaseException) -> bool:
    """Identify HTTP 429 and common provider rate-limit errors."""
    pending = [exc]
    seen: set[int] = set()

    while pending:
        current = pending.pop()

        if id(current) in seen:
            continue

        seen.add(id(current))

        status_code = getattr(current, "status_code", None)
        response = getattr(current, "response", None)
        response_status = getattr(response, "status_code", None)
        message = str(current).casefold()

        if (
            status_code == 429
            or response_status == 429
            or "rate limit" in message
            or "rate_limit" in message
            or "too many requests" in message
            or "resource_exhausted" in message
        ):
            return True

        if isinstance(current, BaseExceptionGroup):
            pending.extend(current.exceptions)

        if current.__cause__ is not None:
            pending.append(current.__cause__)

        if current.__context__ is not None:
            pending.append(current.__context__)

    return False


def diagnose_photo(
    image: bytes,
    mime_type: str,
    note: str = "",
    language: Language = "en",
) -> PhotoDiagnosis | None:
    """Diagnose a home-service problem from an image using Gemini.

    Returns None when diagnosis is unavailable or fails for a non-rate-limit
    reason. Re-raises the original exception when a provider rate limit is
    detected. Callers must handle provider rate-limit exceptions explicitly.

    This is a synchronous, blocking network call. Its total duration may
    exceed the configured request timeout because the client may retry
    failed requests. Async callers should use asyncio.to_thread() or an
    asynchronous implementation to avoid blocking the event loop.
    """
    settings = get_settings()

    # Validate before constructing a model or making a network call.
    if not settings.google_api_key:
        logger.warning("Photo diagnosis unavailable: Google API key is missing")
        return None

    if not image:
        logger.warning("Photo diagnosis skipped: empty image")
        return None

    if mime_type not in SUPPORTED_IMAGE_TYPES:
        logger.warning("Photo diagnosis skipped: unsupported image MIME type")
        return None

    max_bytes = settings.max_image_mb * 1024 * 1024
    if len(image) > max_bytes:
        logger.warning("Photo diagnosis skipped: image exceeds size limit")
        return None

    try:
        from langchain_google_genai import ChatGoogleGenerativeAI

        prompt = PROMPT_PATH.read_text(encoding="utf-8")
        encoded_image = base64.b64encode(image).decode("utf-8")

        user_text = prompt.replace("{language}", language)

        if note.strip():
            user_text += f"\n\nUser note: {note.strip()}"

        message = HumanMessage(
            content=[
                {"type": "text", "text": user_text},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime_type};base64,{encoded_image}"},
                },
            ]
        )

        model = ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            google_api_key=settings.google_api_key,
            request_timeout=20,
        )

        result = model.with_structured_output(PhotoDiagnosis).invoke([message])

        if not isinstance(result, PhotoDiagnosis):
            if result is None:
                logger.warning("Photo diagnosis failed: empty structured output")
                return None

            try:
                result = PhotoDiagnosis.model_validate(result)
            except Exception:
                logger.warning(
                    "Photo diagnosis failed: invalid structured output (%s)",
                    type(result).__name__,
                )
                return None

        return result

    except Exception as exc:
        if is_rate_limit_error(exc):
            logger.warning(
                "Photo diagnosis rate limit reached (%s): %s",
                type(exc).__name__,
                exc,
            )
            raise

        logger.warning(
            "Photo diagnosis failed (%s): %s",
            type(exc).__name__,
            exc,
        )
        return None
