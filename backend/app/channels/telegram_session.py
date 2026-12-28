"""Database-backed conversation sessions for Telegram chats."""

import logging
from datetime import UTC, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import Insert as PostgresInsert
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import Insert as SQLiteInsert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError

from app.db.models import ChatSession, User, utcnow
from app.db.session import get_session_factory

logger = logging.getLogger(__name__)

SESSION_TIMEOUT = timedelta(hours=24)


def get_or_create_telegram_session(
    chat_id: int,
    *,
    force_new: bool = False,
) -> UUID | None:
    """Return an active session ID for a Telegram chat.

    Create a new session when requested or when the previous
    session has been inactive for more than 24 hours.

    Return None if the database is unavailable so the agent
    can continue without conversation persistence.
    """
    try:
        with get_session_factory()() as db:
            telegram_id = str(chat_id)

            dialect = db.get_bind().dialect.name
            insert_user: PostgresInsert | SQLiteInsert

            if dialect == "postgresql":
                insert_user = pg_insert(User)
            elif dialect == "sqlite":
                insert_user = sqlite_insert(User)
            else:
                raise RuntimeError("Unsupported Telegram session database")

            db.execute(
                insert_user.values(
                    telegram_id=telegram_id,
                ).on_conflict_do_nothing(
                    index_elements=[User.telegram_id],
                )
            )

            user = db.scalar(select(User).where(User.telegram_id == telegram_id).with_for_update())

            if user is None:
                raise RuntimeError("Telegram user could not be resolved")

            now = utcnow()

            chat_session = None

            if not force_new:
                chat_session = db.scalar(
                    select(ChatSession)
                    .where(ChatSession.user_id == user.id)
                    .order_by(
                        ChatSession.last_seen_at.desc(),
                        ChatSession.created_at.desc(),
                    )
                    .limit(1)
                )

            if chat_session is not None:
                last_seen = chat_session.last_seen_at

                # SQLite may return timestamps without timezone info.
                if last_seen.tzinfo is None:
                    last_seen = last_seen.replace(tzinfo=UTC)

                if now - last_seen > SESSION_TIMEOUT:
                    chat_session = None

            if chat_session is None:
                chat_session = ChatSession(
                    user_id=user.id,
                    created_at=now,
                    last_seen_at=now,
                )
                db.add(chat_session)
            else:
                chat_session.last_seen_at = now

            db.flush()
            session_id = chat_session.id
            db.commit()

            return session_id
    except IntegrityError as exc:
        logger.error(
            "Telegram session integrity error (%s); continuing without a session",
            type(exc).__name__,
        )
        return None

    except Exception as exc:
        logger.warning(
            "Telegram session database unavailable (%s); continuing without a session",
            type(exc).__name__,
        )
        return None
