"""Search for providers after all required service details are known."""

import logging
from collections.abc import Callable

from app.agent.nodes.clarify import missing_fields
from app.agent.state import AgentState, ProviderResult
from app.db.session import get_session_factory
from app.tools.providers import search_providers

logger = logging.getLogger(__name__)

ProviderSearcher = Callable[
    [str, str, str | None],
    list[ProviderResult],
]


def default_provider_searcher(
    service: str,
    city: str,
    area: str | None,
) -> list[ProviderResult]:
    """Search the database and convert ORM objects to plain dictionaries."""
    with get_session_factory()() as db:
        providers = search_providers(
            db,
            service,
            city,
            limit=3,
            area=area,
        )

        return [
            {
                "name": provider.name,
                "area": provider.area,
                "rating": float(provider.rating),
                "price_min": int(provider.price_min),
                "price_max": int(provider.price_max),
            }
            for provider in providers
        ]


def find_providers_node(
    state: AgentState,
    provider_searcher: ProviderSearcher | None = None,
) -> AgentState:
    """Find up to three providers when the request is complete."""
    request = state.get("request")

    if request is None or missing_fields(request):
        return {}

    city = request.city
    if city is None:
        return {}

    searcher = provider_searcher or default_provider_searcher

    try:
        providers = searcher(
            request.service,
            city,
            request.area,
        )
    except Exception:
        logger.exception("Provider search failed")
        return {"provider_search_status": "error"}

    return {
        "providers": providers,
        "provider_search_status": "found" if providers else "not_found",
    }
