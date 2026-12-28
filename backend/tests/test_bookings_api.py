from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.db.models import Booking, ChatSession, Provider, ProviderSlot, Service, User
from app.db.session import get_db
from app.main import app


def seed_booking_data(
    db_session_factory: sessionmaker[Session],
    starts_at: list[datetime] | None = None,
    booked: set[int] | None = None,
) -> tuple[int, list[int]]:
    starts_at = starts_at or [datetime.now(UTC) + timedelta(hours=2)]
    booked = booked or set()

    with db_session_factory() as db:
        db.add(Service(code="plumber", name="Plumber"))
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

        slots = [
            ProviderSlot(
                provider_id=provider.id,
                starts_at=start,
                ends_at=start + timedelta(hours=1),
                is_booked=index in booked,
            )
            for index, start in enumerate(starts_at)
        ]
        db.add_all(slots)
        db.commit()
        return provider.id, [slot.id for slot in slots]


def booking_payload(provider_id: int, slot_id: int, **overrides: object) -> dict[str, object]:
    return {
        "provider_id": provider_id,
        "slot_id": slot_id,
        "service": "plumber",
        "city": "Vijayawada",
        "area": "Benz Circle",
        "problem": "Leaking kitchen tap",
        "urgency": "flexible",
        **overrides,
    }


def test_list_provider_slots_returns_future_unbooked_slots_ordered_and_limited(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    now = datetime.now(UTC)
    starts_at = [now - timedelta(hours=1)]
    starts_at.extend(now + timedelta(hours=1 + index) for index in range(22))
    provider_id, slot_ids = seed_booking_data(db_session_factory, starts_at, {2})

    response = client.get(f"/api/v1/providers/{provider_id}/slots")

    assert response.status_code == 200
    slots = response.json()
    assert len(slots) == 20
    assert [slot["slot_id"] for slot in slots] == [
        slot_id for index, slot_id in enumerate(slot_ids) if index not in {0, 2}
    ][:20]
    starts = [datetime.fromisoformat(slot["starts_at"]) for slot in slots]
    starts = [start.replace(tzinfo=UTC) if start.tzinfo is None else start for start in starts]
    assert starts == sorted(starts)
    assert all(start > now for start in starts)


def test_list_provider_slots_returns_404_for_unknown_provider(client: TestClient) -> None:
    response = client.get("/api/v1/providers/999/slots")

    assert response.status_code == 404
    assert response.json() == {"detail": "Provider not found"}


def test_create_booking_creates_session_and_user(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    provider_id, slot_ids = seed_booking_data(db_session_factory)

    response = client.post(
        "/api/v1/bookings",
        json=booking_payload(provider_id, slot_ids[0]),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["booking_id"] > 0
    assert body["status"] == "pending"
    assert body["provider"]["id"] == provider_id
    assert body["provider"]["name"] == "Test Plumber"
    assert body["slot"]["slot_id"] == slot_ids[0]
    assert body["slot"]["starts_at"]
    assert body["slot"]["ends_at"]

    with db_session_factory() as db:
        slot = db.get(ProviderSlot, slot_ids[0])
        assert slot is not None and slot.is_booked
        chat_session = db.query(ChatSession).one()
        assert chat_session.user_id is not None
        assert db.get(User, chat_session.user_id) is not None


def test_create_booking_reuses_session_user(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    provider_id, slot_ids = seed_booking_data(db_session_factory)
    session_id = uuid4()

    with db_session_factory() as db:
        user = User(name="Existing user")
        db.add(user)
        db.flush()
        chat_session = ChatSession(id=session_id, user_id=user.id)
        db.add(chat_session)
        db.commit()
        user_id = user.id

    response = client.post(
        "/api/v1/bookings",
        json=booking_payload(provider_id, slot_ids[0], session_id=str(session_id)),
    )

    assert response.status_code == 201
    with db_session_factory() as db:
        chat_session = db.get(ChatSession, session_id)
        assert chat_session is not None
        assert chat_session.user_id == user_id
        assert db.query(User).count() == 1


def test_create_booking_returns_404_for_unknown_session_and_keeps_slot_free(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    provider_id, slot_ids = seed_booking_data(db_session_factory)

    response = client.post(
        "/api/v1/bookings",
        json=booking_payload(provider_id, slot_ids[0], session_id=str(uuid4())),
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Chat session not found"}
    with db_session_factory() as db:
        slot = db.get(ProviderSlot, slot_ids[0])
        assert slot is not None and not slot.is_booked


def test_create_booking_rejects_invalid_session_id(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    provider_id, slot_ids = seed_booking_data(db_session_factory)

    response = client.post(
        "/api/v1/bookings",
        json=booking_payload(provider_id, slot_ids[0], session_id="not-a-uuid"),
    )

    assert response.status_code == 422
    with db_session_factory() as db:
        slot = db.get(ProviderSlot, slot_ids[0])
        assert slot is not None and not slot.is_booked


def test_create_booking_returns_409_when_slot_is_booked(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    provider_id, slot_ids = seed_booking_data(db_session_factory, booked={0})

    response = client.post(
        "/api/v1/bookings",
        json=booking_payload(provider_id, slot_ids[0]),
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "Slot is already booked"}


@pytest.mark.parametrize(
    ("provider_id", "slot_id", "expected_detail"),
    [
        (999, 1, "Provider not found"),
        (1, 999, "Slot not found"),
    ],
)
def test_create_booking_returns_404_for_unknown_provider_or_slot(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
    provider_id: int,
    slot_id: int,
    expected_detail: str,
) -> None:
    actual_provider_id, slot_ids = seed_booking_data(db_session_factory)
    actual_slot_id = slot_ids[0]
    request_provider_id = provider_id if provider_id == 999 else actual_provider_id
    request_slot_id = slot_id if slot_id == 999 else actual_slot_id

    response = client.post(
        "/api/v1/bookings",
        json=booking_payload(request_provider_id, request_slot_id),
    )

    assert response.status_code == 404
    assert response.json() == {"detail": expected_detail}


def test_create_booking_returns_422_when_slot_belongs_to_another_provider(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    _, slot_ids = seed_booking_data(db_session_factory)
    with db_session_factory() as db:
        other_provider = Provider(
            name="Other Provider",
            phone="9000000002",
            service_code="plumber",
            city="Vijayawada",
            area="Governorpet",
            price_min=200,
            price_max=500,
            is_active=True,
        )
        db.add(other_provider)
        db.commit()
        other_provider_id = other_provider.id

    response = client.post(
        "/api/v1/bookings",
        json=booking_payload(other_provider_id, slot_ids[0]),
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "Slot does not belong to provider"}


def test_create_booking_returns_422_when_slot_is_in_the_past(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    provider_id, slot_ids = seed_booking_data(
        db_session_factory,
        [datetime.now(UTC) - timedelta(hours=1)],
    )

    response = client.post(
        "/api/v1/bookings",
        json=booking_payload(provider_id, slot_ids[0]),
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "Slot is in the past"}


def test_create_booking_rejects_mismatched_provider_service(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    provider_id, slot_ids = seed_booking_data(db_session_factory)

    response = client.post(
        "/api/v1/bookings",
        json=booking_payload(provider_id, slot_ids[0], service="electrician"),
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "Service does not match provider"}

    with db_session_factory() as db:
        slot = db.get(ProviderSlot, slot_ids[0])
        assert slot is not None and not slot.is_booked


@pytest.mark.parametrize("initial_status", ["pending", "confirmed"])
def test_cancel_booking_frees_slot_and_allows_rebooking(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
    initial_status: str,
) -> None:
    provider_id, slot_ids = seed_booking_data(db_session_factory)
    slot_id = slot_ids[0]
    booking_response = client.post(
        "/api/v1/bookings",
        json=booking_payload(provider_id, slot_id),
    )
    booking_id = booking_response.json()["booking_id"]

    if initial_status == "confirmed":
        with db_session_factory() as db:
            booking = db.get(Booking, booking_id)
            assert booking is not None
            booking.status = "confirmed"
            db.commit()

    response = client.post(f"/api/v1/bookings/{booking_id}/cancel")

    assert response.status_code == 200
    assert response.json()["booking_id"] == booking_id
    assert response.json()["status"] == "cancelled"
    assert response.json()["slot"]["slot_id"] == slot_id

    available_response = client.get(f"/api/v1/providers/{provider_id}/slots")
    assert available_response.status_code == 200
    assert slot_id in [slot["slot_id"] for slot in available_response.json()]

    rebooking_response = client.post(
        "/api/v1/bookings",
        json=booking_payload(provider_id, slot_id),
    )
    assert rebooking_response.status_code == 201


def test_cancel_booking_returns_404_for_unknown_booking(client: TestClient) -> None:
    response = client.post("/api/v1/bookings/999/cancel")

    assert response.status_code == 404
    assert response.json() == {"detail": "Booking not found"}


def test_cancel_booking_returns_409_when_already_cancelled(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    provider_id, slot_ids = seed_booking_data(db_session_factory)
    booking_response = client.post(
        "/api/v1/bookings",
        json=booking_payload(provider_id, slot_ids[0]),
    )
    booking_id = booking_response.json()["booking_id"]

    first_cancel = client.post(f"/api/v1/bookings/{booking_id}/cancel")
    response = client.post(f"/api/v1/bookings/{booking_id}/cancel")

    assert first_cancel.status_code == 200
    assert response.status_code == 409
    assert response.json() == {"detail": "Booking is already cancelled"}


def test_cancel_booking_rejects_non_cancellable_status(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    provider_id, slot_ids = seed_booking_data(db_session_factory)
    booking_response = client.post(
        "/api/v1/bookings",
        json=booking_payload(provider_id, slot_ids[0]),
    )
    booking_id = booking_response.json()["booking_id"]

    with db_session_factory() as db:
        booking = db.get(Booking, booking_id)
        assert booking is not None
        booking.status = "completed"
        db.commit()

    response = client.post(f"/api/v1/bookings/{booking_id}/cancel")

    assert response.status_code == 409
    assert response.json() == {"detail": "Booking cannot be cancelled from status 'completed'"}
    with db_session_factory() as db:
        slot = db.get(ProviderSlot, slot_ids[0])
        assert slot is not None and slot.is_booked


@pytest.fixture
def concurrent_booking_client(
    tmp_path: Path,
) -> Generator[tuple[int, int], None, None]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'concurrent-bookings.db'}",
        connect_args={"check_same_thread": False, "timeout": 20},
    )
    testing_session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    Base.metadata.create_all(engine)

    def override_get_db() -> Generator[Session, None, None]:
        with testing_session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    provider_id, slot_ids = seed_booking_data(testing_session_factory)

    try:
        yield provider_id, slot_ids[0]
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_concurrent_bookings_only_one_request_succeeds(
    concurrent_booking_client: tuple[int, int],
) -> None:
    provider_id, slot_id = concurrent_booking_client
    barrier = Barrier(2)

    def submit_booking() -> int:
        barrier.wait(timeout=10)
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/bookings",
                json=booking_payload(provider_id, slot_id),
            )
        return response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(submit_booking) for _ in range(2)]
        statuses = [future.result() for future in futures]

    assert sorted(statuses) == [201, 409]


def _book_slot(client: TestClient, provider_id: int, slot_id: int) -> int:
    response = client.post("/api/v1/bookings", json=booking_payload(provider_id, slot_id))
    assert response.status_code == 201
    booking_id: int = response.json()["booking_id"]
    return booking_id


def test_database_rejects_second_active_booking_for_same_slot(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    provider_id, slot_ids = seed_booking_data(db_session_factory)
    booking_id = _book_slot(client, provider_id, slot_ids[0])

    with db_session_factory() as db:
        existing = db.get(Booking, booking_id)
        assert existing is not None
        db.add(
            Booking(
                user_id=existing.user_id,
                provider_id=existing.provider_id,
                slot_id=existing.slot_id,
                service_code=existing.service_code,
                urgency=existing.urgency,
                city=existing.city,
                status="pending",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()


def test_cancelled_bookings_do_not_block_the_slot(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    provider_id, slot_ids = seed_booking_data(db_session_factory)

    for _ in range(2):
        booking_id = _book_slot(client, provider_id, slot_ids[0])
        assert client.post(f"/api/v1/bookings/{booking_id}/cancel").status_code == 200

    _book_slot(client, provider_id, slot_ids[0])

    with db_session_factory() as db:
        statuses = sorted(db.scalars(select(Booking.status).where(Booking.slot_id == slot_ids[0])))
    assert statuses == ["cancelled", "cancelled", "pending"]


def test_create_booking_returns_409_when_index_blocks_duplicate(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    provider_id, slot_ids = seed_booking_data(db_session_factory)
    _book_slot(client, provider_id, slot_ids[0])

    # Simulate a slot flag that is out of sync with its active booking.
    with db_session_factory() as db:
        slot = db.get(ProviderSlot, slot_ids[0])
        assert slot is not None
        slot.is_booked = False
        db.commit()

    response = client.post("/api/v1/bookings", json=booking_payload(provider_id, slot_ids[0]))

    assert response.status_code == 409
    assert response.json() == {"detail": "Slot is already booked"}
    with db_session_factory() as db:
        active = db.scalars(
            select(Booking).where(Booking.slot_id == slot_ids[0], Booking.status != "cancelled")
        ).all()
    assert len(active) == 1
