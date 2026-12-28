import base64
import logging
import time
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response, UploadFile
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.agent.graph import run_agent
from app.api.ratelimit import limiter
from app.api.v1.chat import get_or_create_chat_session, to_chat_out
from app.core.config import get_settings
from app.db.session import get_db
from app.schemas.api import VoiceOut
from app.voice.stt import STTUnavailableError, transcribe
from app.voice.tts import synthesize

settings = get_settings()

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/voice", response_model=VoiceOut)
@limiter.limit(settings.voice_rate_limit)
async def voice(
    request: Request,
    response: Response,
    file: UploadFile,
    db: Annotated[Session, Depends(get_db)],
    session_id: Annotated[UUID | None, Form()] = None,
) -> VoiceOut:
    total_start = time.perf_counter()

    content_type = (file.content_type or "").lower().partition(";")[0].strip()
    if not (content_type.startswith("audio/") or content_type == "video/webm"):
        raise HTTPException(status_code=415, detail="Unsupported audio file type")

    audio = await file.read()
    if not audio:
        raise HTTPException(status_code=400, detail="Empty audio file")
    max_audio_bytes = get_settings().max_audio_mb * 1024 * 1024
    if len(audio) > max_audio_bytes:
        raise HTTPException(status_code=413, detail="Audio file too large")

    chat_session = get_or_create_chat_session(db, session_id)

    stt_start = time.perf_counter()
    try:
        transcript = await transcribe(audio, file.filename or "audio.webm")
    except STTUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    stt_ms = round((time.perf_counter() - stt_start) * 1000, 2)

    if not transcript.text:
        raise HTTPException(status_code=422, detail="Could not hear anything. Try again.")

    agent_start = time.perf_counter()
    state = await run_in_threadpool(
        run_agent,
        transcript.text,
        chat_session.id,
    )
    chat_session.language = state.get("language", "en")
    db.commit()
    out = to_chat_out(state, chat_session.id)
    agent_ms = round((time.perf_counter() - agent_start) * 1000, 2)

    tts_start = time.perf_counter()
    audio_reply = await synthesize(out.reply, out.language)
    tts_ms = round((time.perf_counter() - tts_start) * 1000, 2)

    reply_audio_base64 = base64.b64encode(audio_reply).decode() if audio_reply else None

    total_ms = round((time.perf_counter() - total_start) * 1000, 2)

    timings_ms = {
        "stt": stt_ms,
        "agent": agent_ms,
        "tts": tts_ms,
        "total": total_ms,
    }

    logger.info(
        "Voice latency: stt_provider=%s stt_ms=%.2f agent_ms=%.2f tts_ms=%.2f total_ms=%.2f",
        transcript.provider,
        stt_ms,
        agent_ms,
        tts_ms,
        total_ms,
        extra={
            "stt_provider": transcript.provider,
            "stt_ms": stt_ms,
            "agent_ms": agent_ms,
            "tts_ms": tts_ms,
            "total_ms": total_ms,
        },
    )

    return VoiceOut(
        **out.model_dump(),
        transcript=transcript.text,
        stt_provider=transcript.provider,
        stt_confidence=transcript.confidence,
        stt_language=transcript.language,
        reply_audio_base64=reply_audio_base64,
        timings_ms=timings_ms,
    )
