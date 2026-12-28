from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.agent.graph import run_agent
from app.agent.state import AgentState
from app.api.ratelimit import limiter
from app.core.config import get_settings
from app.db.models import ChatSession, utcnow
from app.db.session import get_db
from app.schemas.api import ChatIn, ChatOut
from app.tools.pricing import estimate_price

settings = get_settings()

router = APIRouter()


def to_chat_out(
    state: AgentState,
    session_id: UUID | None = None,
) -> ChatOut:
    request = state["request"]
    price = estimate_price(request.service, request.city) if request.city else None

    return ChatOut(
        reply=state["reply"],
        session_id=session_id,
        language=state.get("language", "en"),
        request=request,
        safety_steps=state.get("safety_steps", []),
        price_range=price,
    )


def get_or_create_chat_session(db: Session, session_id: UUID | None) -> ChatSession:
    if session_id is None:
        chat_session = ChatSession()
        db.add(chat_session)
        db.commit()
        db.refresh(chat_session)
        return chat_session

    existing_session = db.get(ChatSession, session_id)
    if existing_session is None:
        raise HTTPException(
            status_code=404,
            detail="Chat session not found",
        )

    chat_session = existing_session
    chat_session.last_seen_at = utcnow()
    db.commit()
    return chat_session


@router.post("/chat", response_model=ChatOut)
@limiter.limit(settings.chat_rate_limit)
async def chat(
    request: Request,
    response: Response,
    body: ChatIn,
    db: Annotated[Session, Depends(get_db)],
) -> ChatOut:
    chat_session = get_or_create_chat_session(db, body.session_id)

    state = await run_in_threadpool(
        run_agent,
        body.message,
        chat_session.id,
    )

    chat_session.language = state.get("language", "en")
    db.commit()

    return to_chat_out(state, chat_session.id)
