from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models import Provider, Service
from app.db.session import get_db
from app.main import app


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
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

    with testing_session_local() as db:
        db.add_all(
            [
                Service(code="plumber", name="Plumber"),
                Service(code="electrician", name="Electrician"),
            ]
        )
        db.add_all(
            [
                Provider(
                    id=1,
                    name="Best Plumber",
                    phone="9000000001",
                    service_code="plumber",
                    city="Vijayawada",
                    area="Benz Circle",
                    rating=4.9,
                    price_min=200,
                    price_max=500,
                    is_active=True,
                ),
                Provider(
                    id=2,
                    name="Good Plumber",
                    phone="9000000002",
                    service_code="plumber",
                    city="Vijayawada",
                    area="Governorpet",
                    rating=4.5,
                    price_min=250,
                    price_max=600,
                    is_active=True,
                ),
                Provider(
                    id=3,
                    name="Other City Plumber",
                    phone="9000000003",
                    service_code="plumber",
                    city="Guntur",
                    area="Brodipet",
                    rating=4.8,
                    price_min=200,
                    price_max=550,
                    is_active=True,
                ),
                Provider(
                    id=4,
                    name="Electrician",
                    phone="9000000004",
                    service_code="electrician",
                    city="Vijayawada",
                    area="Patamata",
                    rating=4.7,
                    price_min=300,
                    price_max=700,
                    is_active=True,
                ),
                Provider(
                    id=5,
                    name="Inactive Plumber",
                    phone="9000000005",
                    service_code="plumber",
                    city="Vijayawada",
                    area="Auto Nagar",
                    rating=5.0,
                    price_min=200,
                    price_max=500,
                    is_active=False,
                ),
            ]
        )
        db.commit()

    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_providers_filter_by_service_and_city(client: TestClient) -> None:
    response = client.get(
        "/api/v1/providers",
        params={"service": "plumber", "city": "Vijayawada"},
    )

    assert response.status_code == 200
    providers = response.json()

    assert len(providers) == 2
    assert all(provider["service_code"] == "plumber" for provider in providers)
    assert all(provider["city"] == "Vijayawada" for provider in providers)


def test_providers_sorted_by_rating_descending(client: TestClient) -> None:
    response = client.get(
        "/api/v1/providers",
        params={"service": "plumber", "city": "Vijayawada"},
    )

    assert response.status_code == 200
    ratings = [provider["rating"] for provider in response.json()]

    assert ratings == [4.9, 4.5]


def test_providers_limit(client: TestClient) -> None:
    response = client.get(
        "/api/v1/providers",
        params={"service": "plumber", "city": "Vijayawada", "limit": 1},
    )

    assert response.status_code == 200
    providers = response.json()

    assert len(providers) == 1
    assert providers[0]["name"] == "Best Plumber"


def test_inactive_providers_are_not_returned(client: TestClient) -> None:
    response = client.get(
        "/api/v1/providers",
        params={"service": "plumber", "city": "Vijayawada"},
    )

    assert response.status_code == 200
    names = [provider["name"] for provider in response.json()]

    assert "Inactive Plumber" not in names


def test_providers_missing_city_returns_422(client: TestClient) -> None:
    response = client.get(
        "/api/v1/providers",
        params={"service": "plumber"},
    )

    assert response.status_code == 422
