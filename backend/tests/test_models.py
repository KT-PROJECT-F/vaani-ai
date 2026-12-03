import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models import (
    Address,
    Booking,
    ChatSession,
    ManualTicket,
    Provider,
    ProviderSlot,
    Rating,
    Service,
    User,
)


@pytest.fixture
def db_session() -> Iterator[Session]:
    """Create an isolated in-memory SQLite database for each test."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(
        connection: sqlite3.Connection,
        _record: object,
    ) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)

    testing_session = sessionmaker(bind=engine, expire_on_commit=False)

    with testing_session() as session:
        yield session

    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def booking(db_session: Session) -> Booking:
    """Create all database records required for a booking."""
    service = Service(
        code="plumbing",
        name="Plumbing",
    )
    user = User(
        name="Test User",
        phone="+919999999999",
    )

    db_session.add_all([service, user])
    db_session.flush()

    provider = Provider(
        name="Test Provider",
        phone="+918888888888",
        service_code=service.code,
        city="Hyderabad",
        area="Madhapur",
        price_min=200,
        price_max=600,
    )

    db_session.add(provider)
    db_session.flush()

    now = datetime.now(UTC)

    slot = ProviderSlot(
        provider_id=provider.id,
        starts_at=now,
        ends_at=now + timedelta(hours=1),
    )

    db_session.add(slot)
    db_session.flush()

    booking_record = Booking(
        user_id=user.id,
        provider_id=provider.id,
        slot_id=slot.id,
        service_code=service.code,
        problem="Leaking tap",
        urgency="normal",
        city="Hyderabad",
        area="Madhapur",
        status="confirmed",
    )

    db_session.add(booking_record)
    db_session.commit()

    return booking_record


def test_create_address(db_session: Session) -> None:
    user = User(
        name="Test User",
        phone="+919999999999",
    )
    db_session.add(user)
    db_session.flush()

    address = Address(
        user_id=user.id,
        label="home",
        line1="10 Main Road",
        area="Madhapur",
        city="Hyderabad",
    )

    db_session.add(address)
    db_session.commit()

    saved_address = db_session.get(Address, address.id)

    assert saved_address is not None
    assert saved_address.label == "home"
    assert saved_address.city == "Hyderabad"


def test_address_rejects_unsupported_city(db_session: Session) -> None:
    user = User(
        name="Test User",
        phone="+919999999999",
    )
    db_session.add(user)
    db_session.flush()

    address = Address(
        user_id=user.id,
        label="home",
        line1="10 Main Road",
        area="Madhapur",
        city="Chennai",
    )

    db_session.add(address)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_create_rating(db_session: Session, booking: Booking) -> None:
    rating = Rating(
        booking_id=booking.id,
        stars=5,
        comment="Excellent service",
    )

    db_session.add(rating)
    db_session.commit()

    saved_rating = db_session.get(Rating, rating.id)

    assert saved_rating is not None
    assert saved_rating.stars == 5
    assert saved_rating.comment == "Excellent service"


@pytest.mark.parametrize("stars", [0, 6])
def test_rating_rejects_invalid_stars(
    db_session: Session,
    booking: Booking,
    stars: int,
) -> None:
    rating = Rating(
        booking_id=booking.id,
        stars=stars,
    )

    db_session.add(rating)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_rating_rejects_duplicate_booking(
    db_session: Session,
    booking: Booking,
) -> None:
    first_rating = Rating(
        booking_id=booking.id,
        stars=5,
    )
    db_session.add(first_rating)
    db_session.commit()

    duplicate_rating = Rating(
        booking_id=booking.id,
        stars=4,
    )
    db_session.add(duplicate_rating)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_create_manual_ticket(db_session: Session) -> None:
    chat_session = ChatSession(id=uuid4())
    db_session.add(chat_session)
    db_session.flush()

    ticket = ManualTicket(
        session_id=chat_session.id,
        message="Customer needs help from a human agent",
        reason="unclear_response",
        status="open",
    )

    db_session.add(ticket)
    db_session.commit()

    saved_ticket = db_session.get(ManualTicket, ticket.id)

    assert saved_ticket is not None
    assert saved_ticket.status == "open"
    assert saved_ticket.reason == "unclear_response"
