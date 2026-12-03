import os
from collections.abc import Iterator

import pytest

# Tests never call real LLMs or speech APIs.
os.environ["GROQ_API_KEY"] = ""
os.environ["GOOGLE_API_KEY"] = ""
os.environ["ENABLE_LOCAL_FALLBACKS"] = "false"


@pytest.fixture(autouse=True)
def clear_caches() -> None:
    from app.agent.graph import get_agent
    from app.core.config import get_settings

    get_settings.cache_clear()
    get_agent.cache_clear()


@pytest.fixture(autouse=True)
def use_test_database() -> Iterator[None]:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session, sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.db.models import Base
    from app.db.session import get_db
    from app.main import app

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    test_session_factory = sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )

    def override_get_db() -> Iterator[Session]:
        db = test_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        yield
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()
