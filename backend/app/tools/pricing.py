"""Price estimate tool. Starter prices are rough sample ranges in rupees for a basic visit.

TODO (Pair 3): move to the database, vary by city, add an overcharge warning.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Provider

BASE_PRICES: dict[str, tuple[int, int]] = {
    "plumber": (200, 600),
    "electrician": (200, 600),
    "water_tanker": (500, 1200),
    "ac_repair": (400, 1500),
    "carpenter": (300, 900),
    "house_cleaning": (1500, 4000),
    "pest_control": (800, 2500),
    "appliance_repair": (300, 1200),
    "ro_service": (300, 800),
    "painter": (2000, 8000),
}

CITY_MULTIPLIER: dict[str, float] = {"Hyderabad": 1.2, "Visakhapatnam": 1.1}


def estimate_price(service: str, city: str) -> tuple[int, int] | None:
    base = BASE_PRICES.get(service)
    if base is None:
        return None
    m = CITY_MULTIPLIER.get(city, 1.0)
    return round(base[0] * m), round(base[1] * m)


def estimate_price_from_db(
    db: Session,
    service: str,
    city: str,
) -> tuple[int, int] | None:
    price_range = db.execute(
        select(func.min(Provider.price_min), func.max(Provider.price_max)).where(
            Provider.service_code == service,
            Provider.city == city,
            Provider.is_active.is_(True),
        )
    ).one()
    minimum, maximum = price_range
    if minimum is not None and maximum is not None:
        return minimum, maximum
    return estimate_price(service, city)
