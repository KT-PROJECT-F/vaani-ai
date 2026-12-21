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


def diagnose_photo(
    image: bytes,
    mime_type: str,
    note: str = "",
    language: Language = "en",
) -> PhotoDiagnosis | None:
    """Diagnose a home-service problem from an image using Gemini.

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
        logger.warning(
            "Photo diagnosis failed (%s): %s",
            type(exc).__name__,
            exc,
        )
        return None
