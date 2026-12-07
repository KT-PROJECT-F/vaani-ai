"""Provider search tool.

TODO (Pair 3): rank by distance, and wrap this as a LangChain tool for the agent (week 4).
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.db.models import Provider, ProviderSlot


def search_providers(
    db: Session,
    service: str,
    city: str,
    limit: int = 5,
    *,
    area: str | None = None,
    free_within_hours: int | None = None,
) -> list[Provider]:
    stmt = select(Provider).where(
        Provider.service_code == service,
        Provider.city == city,
        Provider.is_active.is_(True),
    )

    if free_within_hours is not None:
        now = datetime.now(UTC)
        deadline = now + timedelta(hours=free_within_hours)

        available_slot = (
            select(ProviderSlot.id)
            .where(
                ProviderSlot.provider_id == Provider.id,
                ProviderSlot.is_booked.is_(False),
                ProviderSlot.starts_at >= now,
                ProviderSlot.starts_at <= deadline,
            )
            .exists()
        )
        stmt = stmt.where(available_slot)

    if area is not None:
        stmt = stmt.order_by(
            case(
                (func.lower(Provider.area) == area.lower(), 0),
                else_=1,
            ),
            Provider.rating.desc(),
        )
    else:
        stmt = stmt.order_by(Provider.rating.desc())

    stmt = stmt.limit(limit)

    return list(db.scalars(stmt))
