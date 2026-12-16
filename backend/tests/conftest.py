import os
from collections.abc import AsyncIterator, Generator
from unittest.mock import AsyncMock, Mock

import edge_tts
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.voice import stt
from app.voice.stt import Transcript

# Tests never call real LLMs or speech APIs.
os.environ["GROQ_API_KEY"] = ""
os.environ["GOOGLE_API_KEY"] = ""
os.environ["ENABLE_LOCAL_FALLBACKS"] = "false"


@pytest.fixture(autouse=True)
def clear_caches() -> Generator[None, None, None]:
    from app.agent.graph import get_agent
    from app.api.ratelimit import limiter
    from app.core.config import get_settings

    get_settings.cache_clear()
    get_agent.cache_clear()
    limiter.reset()

    yield

    limiter.reset()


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


@pytest.fixture
def fake_stt(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    settings = get_settings().model_copy(
        update={
            "groq_api_key": "test-key",
            "enable_local_fallbacks": False,
        }
    )

    monkeypatch.setattr(stt, "get_settings", lambda: settings)

    provider = AsyncMock(
        return_value=Transcript(
            text="I need a plumber in Vijayawada",
            language="en",
            provider="groq-whisper",
            confidence=0.92,
        )
    )

    monkeypatch.setattr(stt, "_groq_transcribe", provider)

    return provider


@pytest.fixture
def fake_tts(monkeypatch: pytest.MonkeyPatch) -> Mock:
    async def stream() -> AsyncIterator[dict[str, object]]:
        yield {"type": "audio", "data": b"fake-audio"}

    communicate = Mock()
    communicate.stream.side_effect = stream

    constructor = Mock(return_value=communicate)

    monkeypatch.setattr(edge_tts, "Communicate", constructor)

    return constructor
