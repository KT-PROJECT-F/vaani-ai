from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session, sessionmaker

import app.agent.nodes.booking as booking_module
from app.agent.nodes.booking import (
    booking_status_node,
    default_booking_lookup,
)
from app.db.models import (
    Booking,
    ChatSession,
    Provider,
    ProviderSlot,
    Service,
    User,
)


@pytest.fixture
def booking_data(
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> dict[str, object]:
    """Create two users, sessions and bookings for lookup tests."""
    monkeypatch.setattr(
        booking_module,
        "get_session_factory",
        lambda: db_session_factory,
    )

    session_id = uuid4()
    other_session_id = uuid4()

    with db_session_factory() as db:
        db.add(Service(code="plumber", name="Plumbing"))
        db.flush()

        user = User(name="Test User")
        other_user = User(name="Other User")
        db.add_all([user, other_user])
        db.flush()

        db.add_all(
            [
                ChatSession(id=session_id, user_id=user.id),
                ChatSession(id=other_session_id, user_id=other_user.id),
            ]
        )

        provider = Provider(
            name="Test Plumber",
            phone="9000000001",
            service_code="plumber",
            city="Vijayawada",
            area="Benz Circle",
            rating=4.8,
            price_min=200,
            price_max=500,
            is_active=True,
        )
        db.add(provider)
        db.flush()

        now = datetime.now(UTC)

        old_slot = ProviderSlot(
            provider_id=provider.id,
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=1),
            is_booked=False,
        )
        latest_slot = ProviderSlot(
            provider_id=provider.id,
            starts_at=now + timedelta(days=2),
            ends_at=now + timedelta(days=2, hours=1),
            is_booked=False,
        )
        other_slot = ProviderSlot(
            provider_id=provider.id,
            starts_at=now + timedelta(days=3),
            ends_at=now + timedelta(days=3, hours=1),
            is_booked=False,
        )
        db.add_all([old_slot, latest_slot, other_slot])
        db.flush()

        old_booking = Booking(
            user_id=user.id,
            provider_id=provider.id,
            slot_id=old_slot.id,
            service_code="plumber",
            problem="Leaking tap",
            urgency="flexible",
            city="Vijayawada",
            area="Benz Circle",
            status="confirmed",
            created_at=now - timedelta(days=2),
        )
        latest_booking = Booking(
            user_id=user.id,
            provider_id=provider.id,
            slot_id=latest_slot.id,
            service_code="plumber",
            problem="Blocked drain",
            urgency="flexible",
            city="Vijayawada",
            area="Benz Circle",
            status="cancelled",
            created_at=now - timedelta(days=1),
        )
        other_booking = Booking(
            user_id=other_user.id,
            provider_id=provider.id,
            slot_id=other_slot.id,
            service_code="plumber",
            problem="Other user's booking",
            urgency="flexible",
            city="Vijayawada",
            area="Benz Circle",
            status="confirmed",
            created_at=now,
        )

        db.add_all([old_booking, latest_booking, other_booking])
        db.commit()

    return {
        "session_id": session_id,
        "other_session_id": other_session_id,
    }


def test_default_booking_lookup_returns_latest_booking_for_session_user(
    booking_data: dict[str, object],
) -> None:
    session_id = booking_data["session_id"]

    assert isinstance(session_id, type(uuid4()))

    result = default_booking_lookup(session_id)

    assert result is not None
    assert result["provider_name"] == "Test Plumber"
    assert result["service_name"] == "Plumbing"
    assert result["status"] == "cancelled"


def test_default_booking_lookup_does_not_return_another_users_booking(
    booking_data: dict[str, object],
) -> None:
    other_session_id = booking_data["other_session_id"]

    assert isinstance(other_session_id, type(uuid4()))

    result = default_booking_lookup(other_session_id)

    assert result is not None
    assert result["status"] == "confirmed"
    assert result["provider_name"] == "Test Plumber"


def test_default_booking_lookup_returns_none_for_unknown_session(
    booking_data: dict[str, object],
) -> None:
    result = default_booking_lookup(uuid4())

    assert result is None


def test_default_booking_lookup_returns_none_when_session_has_no_user(
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        booking_module,
        "get_session_factory",
        lambda: db_session_factory,
    )

    session_id = uuid4()

    with db_session_factory() as db:
        db.add(ChatSession(id=session_id, user_id=None))
        db.commit()

    result = default_booking_lookup(session_id)

    assert result is None


def test_booking_status_node_handles_missing_session() -> None:
    result = booking_status_node({"language": "en"})

    assert "session" in result["reply"].lower()


def test_booking_status_node_handles_missing_booking() -> None:
    result = booking_status_node(
        {
            "session_id": uuid4(),
            "language": "en",
        },
        booking_lookup=lambda session_id: None,
    )

    assert "couldn't find a booking" in result["reply"]


def test_booking_status_node_handles_database_error() -> None:
    def failing_lookup(session_id: object) -> None:
        raise RuntimeError("Database unavailable")

    result = booking_status_node(
        {
            "session_id": uuid4(),
            "language": "en",
        },
        booking_lookup=failing_lookup,
    )

    assert "can't check your booking status" in result["reply"]


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("en", "Your latest booking"),
        ("te", "మీ బుకింగ్ వివరాలు"),
        ("hi", "आपकी बुकिंग का विवरण"),
    ],
)
def test_booking_status_node_responds_in_detected_language(
    language: str,
    expected: str,
) -> None:
    from app.agent.nodes.booking import BookingStatus

    booking: BookingStatus = {
        "provider_name": "Test Plumber",
        "service_name": "Plumbing",
        "slot_start": datetime(2026, 12, 31, 10, 0, tzinfo=UTC),
        "status": "confirmed",
    }

    result = booking_status_node(
        {
            "session_id": uuid4(),
            "language": language,  # type: ignore[typeddict-item]
        },
        booking_lookup=lambda session_id: booking,
    )

    assert expected in result["reply"]
    assert "Thu, 31 Dec 2026 at 03:30 PM IST" in result["reply"]
