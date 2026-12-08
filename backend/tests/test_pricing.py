import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Provider
from app.tools.pricing import BASE_PRICES, estimate_price, estimate_price_from_db


def test_base_price_for_guntur() -> None:
    assert estimate_price("plumber", "Guntur") == (200, 600)


@pytest.mark.parametrize(
    ("city", "expected"),
    [
        ("Hyderabad", (240, 720)),
        ("Visakhapatnam", (220, 660)),
    ],
)
def test_city_multiplier(city: str, expected: tuple[int, int]) -> None:
    assert estimate_price("plumber", city) == expected


def test_unknown_service_returns_none() -> None:
    assert estimate_price("unknown_service", "Guntur") is None


def test_every_supported_service_has_a_price() -> None:
    services = {
        "plumber",
        "electrician",
        "water_tanker",
        "ac_repair",
        "carpenter",
        "house_cleaning",
        "pest_control",
        "appliance_repair",
        "ro_service",
        "painter",
    }

    assert services <= BASE_PRICES.keys()


def test_estimate_price_from_active_providers(
    db_session_factory: sessionmaker[Session],
) -> None:
    with db_session_factory() as db:
        db.add_all(
            [
                Provider(
                    name="Lower priced plumber",
                    phone="9000000001",
                    service_code="plumber",
                    city="Guntur",
                    area="Brodipet",
                    price_min=180,
                    price_max=500,
                    is_active=True,
                ),
                Provider(
                    name="Higher priced plumber",
                    phone="9000000002",
                    service_code="plumber",
                    city="Guntur",
                    area="Arundelpet",
                    price_min=250,
                    price_max=750,
                    is_active=True,
                ),
                Provider(
                    name="Inactive plumber",
                    phone="9000000003",
                    service_code="plumber",
                    city="Guntur",
                    area="Nallapadu",
                    price_min=100,
                    price_max=1000,
                    is_active=False,
                ),
                Provider(
                    name="Other city plumber",
                    phone="9000000004",
                    service_code="plumber",
                    city="Vijayawada",
                    area="Benz Circle",
                    price_min=50,
                    price_max=2000,
                    is_active=True,
                ),
            ]
        )
        db.commit()

        assert estimate_price_from_db(db, "plumber", "Guntur") == (180, 750)


def test_estimate_price_from_db_falls_back_when_no_provider_matches(
    db_session_factory: sessionmaker[Session],
) -> None:
    with db_session_factory() as db:
        assert estimate_price_from_db(db, "plumber", "Guntur") == (200, 600)
        assert estimate_price_from_db(db, "unknown_service", "Guntur") is None
