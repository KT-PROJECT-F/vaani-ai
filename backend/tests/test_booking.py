from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent.nodes import booking as booking_module
from app.db.base import Base
from app.db.models import Booking, ChatSession, Provider, ProviderSlot, Service, User


def test_default_booking_lookup_returns_latest_booking_for_session_user(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    session_id = UUID("12345678-1234-5678-1234-567812345678")
    now = datetime.now(UTC).replace(tzinfo=None)

    with session_factory() as db:
        db.add_all(
            [
                User(id=1, name="Session user"),
                User(id=2, name="Other user"),
                ChatSession(id=session_id, user_id=1),
                Service(code="plumbing", name="Plumbing"),
                Provider(
                    id=1,
                    name="Asha Services",
                    phone="1111111111",
                    service_code="plumbing",
                    city="Guntur",
                    area="Brodipet",
                    price_min=500,
                    price_max=1200,
                ),
                ProviderSlot(
                    id=1,
                    provider_id=1,
                    starts_at=now,
                    ends_at=now + timedelta(hours=1),
                ),
                ProviderSlot(
                    id=2,
                    provider_id=1,
                    starts_at=now + timedelta(days=1),
                    ends_at=now + timedelta(days=1, hours=1),
                ),
                ProviderSlot(
                    id=3,
                    provider_id=1,
                    starts_at=now + timedelta(days=2),
                    ends_at=now + timedelta(days=2, hours=1),
                ),
                Booking(
                    id=1,
                    user_id=1,
                    provider_id=1,
                    slot_id=1,
                    service_code="plumbing",
                    urgency="flexible",
                    city="Guntur",
                    status="pending",
                    created_at=now,
                ),
                Booking(
                    id=2,
                    user_id=1,
                    provider_id=1,
                    slot_id=2,
                    service_code="plumbing",
                    urgency="flexible",
                    city="Guntur",
                    status="confirmed",
                    created_at=now + timedelta(minutes=1),
                ),
                Booking(
                    id=3,
                    user_id=2,
                    provider_id=1,
                    slot_id=3,
                    service_code="plumbing",
                    urgency="flexible",
                    city="Guntur",
                    status="completed",
                    created_at=now + timedelta(minutes=2),
                ),
            ]
        )
        db.commit()

    monkeypatch.setattr(booking_module, "get_session_factory", lambda: session_factory)

    assert booking_module.default_booking_lookup(session_id) == {
        "provider_name": "Asha Services",
        "service_name": "Plumbing",
        "slot_start": now + timedelta(days=1),
        "status": "confirmed",
    }

    engine.dispose()
