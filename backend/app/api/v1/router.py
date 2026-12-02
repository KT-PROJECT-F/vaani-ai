from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, UploadFile
from sqlalchemy.orm import Session

from app.api.ratelimit import limiter
from app.api.v1 import chat, providers, voice
from app.core.config import get_settings
from app.db.session import get_db
from app.schemas.api import ChatIn, ChatOut, ProviderOut, VoiceOut

settings = get_settings()

api_router = APIRouter()


@api_router.post("/chat", response_model=ChatOut)
@limiter.limit(settings.chat_rate_limit)
async def limited_chat(request: Request, response: Response, body: ChatIn) -> ChatOut:
    return await chat.chat(body)


@api_router.post("/voice", response_model=VoiceOut)
@limiter.limit(settings.voice_rate_limit)
async def limited_voice(request: Request, response: Response, file: UploadFile) -> VoiceOut:
    return await voice.voice(file)


@api_router.get("/providers", response_model=list[ProviderOut])
@limiter.limit(settings.providers_rate_limit)
def limited_providers(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[str, Query(examples=["plumber"])],
    city: Annotated[str, Query(examples=["Vijayawada"])],
    limit: Annotated[int, Query(ge=1, le=50)] = 5,
) -> list[ProviderOut]:
    return providers.list_providers(db, service, city, limit)


# TODO (Pair 3): bookings.py, auth.py (mock OTP), admin.py
# TODO (Pair 1): image.py (photo diagnosis, week 6)
