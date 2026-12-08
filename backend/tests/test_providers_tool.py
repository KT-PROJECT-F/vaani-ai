from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Provider, ProviderSlot, Service
from app.tools.providers import search_providers


def create_provider(
    db: Session,
    provider_id: int,
    name: str,
    area: str,
    rating: float = 4.0,
) -> Provider:
    provider = Provider(
        id=provider_id,
        name=name,
        phone=f"90000000{provider_id:02d}",
        service_code="plumber",
        city="Vijayawada",
        area=area,
        rating=rating,
        price_min=200,
        price_max=500,
        is_active=True,
    )
    db.add(provider)
    db.flush()
    return provider


def create_slot(
    db: Session,
    provider: Provider,
    starts_at: datetime,
    is_booked: bool = False,
) -> None:
    db.add(
        ProviderSlot(
            provider_id=provider.id,
            starts_at=starts_at,
            ends_at=starts_at + timedelta(hours=1),
            is_booked=is_booked,
        )
    )


def add_service(db: Session) -> None:
    db.add(Service(code="plumber", name="Plumber"))
    db.commit()


def test_area_matches_are_prioritized(
    db_session_factory: sessionmaker[Session],
) -> None:
    with db_session_factory() as db:
        add_service(db)

        create_provider(db, 1, "Other Area", "Governorpet", 5.0)
        create_provider(db, 2, "Target Area", "Benz Circle", 4.0)
        create_provider(db, 3, "Target Area Best", "BENZ CIRCLE", 4.5)

        db.commit()

        providers = search_providers(
            db,
            "plumber",
            "Vijayawada",
            area="benz circle",
        )

        assert [provider.id for provider in providers] == [3, 2, 1]


def test_free_within_hours_returns_providers_with_available_slots(
    db_session_factory: sessionmaker[Session],
) -> None:
    with db_session_factory() as db:
        add_service(db)

        available = create_provider(db, 1, "Available", "Benz Circle")
        create_provider(db, 2, "No Slot", "Governorpet")

        create_slot(
            db,
            available,
            datetime.now(UTC) + timedelta(hours=2),
        )

        db.commit()

        providers = search_providers(
            db,
            "plumber",
            "Vijayawada",
            free_within_hours=4,
        )

        assert [provider.id for provider in providers] == [1]


def test_booked_slots_are_excluded(
    db_session_factory: sessionmaker[Session],
) -> None:
    with db_session_factory() as db:
        add_service(db)

        booked = create_provider(db, 1, "Booked Provider", "Benz Circle")
        available = create_provider(db, 2, "Available Provider", "Governorpet")

        future_time = datetime.now(UTC) + timedelta(hours=2)

        create_slot(db, booked, future_time, is_booked=True)
        create_slot(db, available, future_time, is_booked=False)

        db.commit()

        providers = search_providers(
            db,
            "plumber",
            "Vijayawada",
            free_within_hours=4,
        )

        assert [provider.id for provider in providers] == [2]


def test_past_slots_are_excluded(
    db_session_factory: sessionmaker[Session],
) -> None:
    with db_session_factory() as db:
        add_service(db)

        past_provider = create_provider(db, 1, "Past Slot", "Benz Circle")
        future_provider = create_provider(db, 2, "Future Slot", "Governorpet")

        create_slot(
            db,
            past_provider,
            datetime.now(UTC) - timedelta(hours=2),
        )
        create_slot(
            db,
            future_provider,
            datetime.now(UTC) + timedelta(hours=2),
        )

        db.commit()

        providers = search_providers(
            db,
            "plumber",
            "Vijayawada",
            free_within_hours=4,
        )

        assert [provider.id for provider in providers] == [2]


def test_area_and_free_slot_filters_work_together(
    db_session_factory: sessionmaker[Session],
) -> None:
    with db_session_factory() as db:
        add_service(db)

        target_area = create_provider(db, 1, "Target Area", "Benz Circle", 4.0)
        other_area = create_provider(db, 2, "Other Area", "Governorpet", 5.0)
        create_provider(db, 3, "No Slot", "Benz Circle", 4.8)

        future_time = datetime.now(UTC) + timedelta(hours=2)

        create_slot(db, target_area, future_time)
        create_slot(db, other_area, future_time)

        db.commit()

        providers = search_providers(
            db,
            "plumber",
            "Vijayawada",
            area="benz circle",
            free_within_hours=4,
        )

        assert [provider.id for provider in providers] == [1, 2]


def test_no_providers_returned_when_no_slots_match(
    db_session_factory: sessionmaker[Session],
) -> None:
    with db_session_factory() as db:
        add_service(db)

        provider = create_provider(db, 1, "Later Provider", "Benz Circle")

        create_slot(
            db,
            provider,
            datetime.now(UTC) + timedelta(hours=10),
        )

        db.commit()

        providers = search_providers(
            db,
            "plumber",
            "Vijayawada",
            free_within_hours=2,
        )

        assert providers == []


def test_old_call_without_new_arguments_is_unchanged(
    db_session_factory: sessionmaker[Session],
) -> None:
    with db_session_factory() as db:
        add_service(db)

        create_provider(db, 1, "Mid", "Governorpet", 4.0)
        create_provider(db, 2, "Best", "Benz Circle", 5.0)
        create_provider(db, 3, "Low", "Benz Circle", 3.0)

        db.commit()

        providers = search_providers(db, "plumber", "Vijayawada")

        assert [provider.id for provider in providers] == [2, 1, 3]
