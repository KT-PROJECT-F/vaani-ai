"""Tests for Telegram conversation session management."""

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from threading import Barrier

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.channels import telegram_session
from app.channels.telegram_session import get_or_create_telegram_session
from app.db.base import Base
from app.db.models import ChatSession, User, utcnow


@pytest.fixture(autouse=True)
def use_test_database(
    monkeypatch: pytest.MonkeyPatch,
    db_session_factory: sessionmaker[Session],
) -> None:
    monkeypatch.setattr(
        telegram_session,
        "get_session_factory",
        lambda: db_session_factory,
    )


def test_creates_user_and_session(
    db_session_factory: sessionmaker[Session],
) -> None:
    session_id = get_or_create_telegram_session(12345)

    assert session_id is not None

    with db_session_factory() as db:
        user = db.scalar(select(User).where(User.telegram_id == "12345"))
        assert user is not None

        session = db.get(ChatSession, session_id)
        assert session is not None
        assert session.user_id == user.id


def test_reuses_active_session() -> None:
    first = get_or_create_telegram_session(12345)
    second = get_or_create_telegram_session(12345)

    assert first is not None
    assert first == second


def test_different_chats_have_separate_sessions() -> None:
    first = get_or_create_telegram_session(12345)
    second = get_or_create_telegram_session(67890)

    assert first is not None
    assert second is not None
    assert first != second


def test_force_new_creates_fresh_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = utcnow()

    monkeypatch.setattr(
        telegram_session,
        "utcnow",
        lambda: now,
    )

    first = get_or_create_telegram_session(12345)

    now += timedelta(seconds=1)

    second = get_or_create_telegram_session(
        12345,
        force_new=True,
    )

    assert first is not None
    assert second is not None
    assert first != second
    assert get_or_create_telegram_session(12345) == second


def test_expired_session_is_replaced(
    db_session_factory: sessionmaker[Session],
) -> None:
    first = get_or_create_telegram_session(12345)
    assert first is not None

    with db_session_factory() as db:
        session = db.get(ChatSession, first)
        assert session is not None

        session.last_seen_at = utcnow() - timedelta(hours=25)
        db.commit()

    second = get_or_create_telegram_session(12345)

    assert second is not None
    assert second != first


def test_last_seen_at_is_updated(
    db_session_factory: sessionmaker[Session],
) -> None:
    session_id = get_or_create_telegram_session(12345)
    assert session_id is not None

    with db_session_factory() as db:
        session = db.get(ChatSession, session_id)
        assert session is not None

        session.last_seen_at = utcnow() - timedelta(hours=1)
        db.commit()
        db.refresh(session)

        previous_last_seen = session.last_seen_at

    assert get_or_create_telegram_session(12345) == session_id

    with db_session_factory() as db:
        session = db.get(ChatSession, session_id)
        assert session is not None
        assert session.last_seen_at > previous_last_seen


def test_database_failure_returns_none(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def unavailable_database() -> None:
        raise RuntimeError("Database unavailable")

    monkeypatch.setattr(
        telegram_session,
        "get_session_factory",
        unavailable_database,
    )

    with caplog.at_level(logging.WARNING):
        result = get_or_create_telegram_session(12345)

    assert result is None
    assert "continuing without a session" in caplog.text


def test_concurrent_requests_reuse_same_session(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'telegram_concurrency.db'}",
        connect_args={
            "check_same_thread": False,
            "timeout": 10,
        },
    )

    session_factory = sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )

    try:
        Base.metadata.create_all(bind=engine)

        monkeypatch.setattr(
            telegram_session,
            "get_session_factory",
            lambda: session_factory,
        )

        barrier = Barrier(2)

        def create_session():
            barrier.wait(timeout=5)
            return get_or_create_telegram_session(12345)

        with ThreadPoolExecutor(max_workers=2) as executor:
            first_future = executor.submit(create_session)
            second_future = executor.submit(create_session)

            first = first_future.result(timeout=15)
            second = second_future.result(timeout=15)

        assert first is not None
        assert second is not None
        assert first == second

        with session_factory() as db:
            users = db.scalars(select(User).where(User.telegram_id == "12345")).all()

            assert len(users) == 1

            sessions = db.scalars(
                select(ChatSession).where(ChatSession.user_id == users[0].id)
            ).all()

            assert len(sessions) == 1
            assert sessions[0].id == first

    finally:
        engine.dispose()
