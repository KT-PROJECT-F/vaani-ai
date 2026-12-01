import pytest

from app.tools.pricing import BASE_PRICES, estimate_price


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
