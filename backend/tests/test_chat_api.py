from collections.abc import Generator
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent.schemas import ServiceRequest
from app.db.base import Base
from app.db.models import ChatSession
from app.db.session import get_db
from app.main import app


@pytest.fixture
def db_session_factory() -> Generator[sessionmaker[Session], None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session_local = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )
    Base.metadata.create_all(bind=engine)

    def override_get_db() -> Generator[Session, None, None]:
        with testing_session_local() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db

    try:
        yield testing_session_local
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def client(
    db_session_factory: sessionmaker[Session],
) -> Generator[TestClient, None, None]:
    with TestClient(app) as test_client:
        yield test_client


def mock_run_agent(message: str) -> dict:
    return {
        "message": message,
        "language": "en",
        "request": ServiceRequest(
            service="electrician",
            city="Guntur",
        ),
        "safety_steps": [],
        "reply": "I can help you find an electrician.",
    }


def test_chat_creates_new_session(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.api.v1.chat.run_agent", mock_run_agent)

    response = client.post(
        "/api/v1/chat",
        json={"message": "Need an electrician in Guntur"},
    )

    assert response.status_code == 200
    session_id = UUID(response.json()["session_id"])

    with db_session_factory() as db:
        chat_session = db.get(ChatSession, session_id)

        assert chat_session is not None
        assert chat_session.language == "en"
        assert chat_session.created_at is not None
        assert chat_session.last_seen_at is not None


def test_chat_reuses_existing_session(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.api.v1.chat.run_agent", mock_run_agent)

    session_id = uuid4()
    original_last_seen = datetime(2020, 1, 1, tzinfo=UTC)

    with db_session_factory() as db:
        db.add(
            ChatSession(
                id=session_id,
                created_at=original_last_seen,
                last_seen_at=original_last_seen,
                language="en",
            )
        )
        db.commit()

    response = client.post(
        "/api/v1/chat",
        json={
            "message": "Need an electrician in Guntur",
            "session_id": str(session_id),
        },
    )

    assert response.status_code == 200
    assert response.json()["session_id"] == str(session_id)

    with db_session_factory() as db:
        chat_session = db.get(ChatSession, session_id)

        assert chat_session is not None
        assert chat_session.last_seen_at is not None

        last_seen_at = chat_session.last_seen_at
        if last_seen_at.tzinfo is None:
            last_seen_at = last_seen_at.replace(tzinfo=UTC)

        assert last_seen_at > original_last_seen


def test_chat_unknown_session_returns_404(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.api.v1.chat.run_agent", mock_run_agent)

    response = client.post(
        "/api/v1/chat",
        json={
            "message": "Need an electrician",
            "session_id": str(uuid4()),
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Chat session not found"


def test_chat_invalid_session_id_returns_422(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/v1/chat",
        json={
            "message": "Need an electrician",
            "session_id": "not-a-valid-uuid",
        },
    )

    assert response.status_code == 422
