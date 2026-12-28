from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import app.agent.nodes.search as search_module
from app.agent.nodes.search import default_provider_searcher, find_providers_node
from app.agent.schemas import ServiceRequest
from app.agent.state import ProviderResult


@pytest.fixture
def complete_request() -> ServiceRequest:
    return ServiceRequest(
        service="plumber",
        problem="Leaking tap",
        urgency="today",
        city="Hyderabad",
        area="Kukatpally",
        time_window="evening",
    )


@pytest.fixture
def sample_providers() -> list[ProviderResult]:
    return [
        {
            "name": "Ravi Plumbing",
            "area": "Kukatpally",
            "rating": 4.8,
            "price_min": 300,
            "price_max": 800,
        },
        {
            "name": "Sri Sai Services",
            "area": "Miyapur",
            "rating": 4.5,
            "price_min": 400,
            "price_max": 900,
        },
    ]


def test_find_providers_returns_results(
    complete_request: ServiceRequest,
    sample_providers: list[ProviderResult],
) -> None:
    calls: list[tuple[str, str, str | None]] = []

    def fake_searcher(
        service: str,
        city: str,
        area: str | None,
    ) -> list[ProviderResult]:
        calls.append((service, city, area))
        return sample_providers

    result = find_providers_node(
        {"request": complete_request},
        provider_searcher=fake_searcher,
    )

    assert calls == [("plumber", "Hyderabad", "Kukatpally")]
    assert result["providers"] == sample_providers
    assert result["provider_search_status"] == "found"


def test_find_providers_skips_incomplete_request() -> None:
    def fake_searcher(
        service: str,
        city: str,
        area: str | None,
    ) -> list[ProviderResult]:
        pytest.fail("Provider search should not run for incomplete requests")

    result = find_providers_node(
        {
            "request": ServiceRequest(
                service="plumber",
                city="Hyderabad",
                urgency="today",
            )
        },
        provider_searcher=fake_searcher,
    )

    assert result == {}


def test_find_providers_returns_not_found(
    complete_request: ServiceRequest,
) -> None:
    def fake_searcher(
        service: str,
        city: str,
        area: str | None,
    ) -> list[ProviderResult]:
        return []

    result = find_providers_node(
        {"request": complete_request},
        provider_searcher=fake_searcher,
    )

    assert result["providers"] == []
    assert result["provider_search_status"] == "not_found"


def test_find_providers_handles_search_error(
    complete_request: ServiceRequest,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def failing_searcher(
        service: str,
        city: str,
        area: str | None,
    ) -> list[ProviderResult]:
        raise RuntimeError("Database unavailable")

    result = find_providers_node(
        {"request": complete_request},
        provider_searcher=failing_searcher,
    )

    assert result["provider_search_status"] == "error"
    assert "providers" not in result
    assert "Provider search failed" in caplog.text


def test_find_providers_skips_missing_request() -> None:
    result = find_providers_node({})

    assert result == {}


def test_default_searcher_passes_limit_and_converts_providers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = MagicMock()
    session_context = MagicMock()
    session_context.__enter__.return_value = db

    session_factory = MagicMock(return_value=session_context)

    monkeypatch.setattr(
        search_module,
        "get_session_factory",
        lambda: session_factory,
    )

    orm_providers = [
        SimpleNamespace(
            name="Ravi Plumbing",
            area="Kukatpally",
            rating=4.8,
            price_min=300,
            price_max=800,
        ),
        SimpleNamespace(
            name="Sri Sai Services",
            area="Miyapur",
            rating=4.5,
            price_min=400,
            price_max=900,
        ),
    ]

    search_mock = MagicMock(return_value=orm_providers)
    monkeypatch.setattr(search_module, "search_providers", search_mock)

    result = default_provider_searcher(
        service="plumber",
        city="Hyderabad",
        area="Kukatpally",
    )

    search_mock.assert_called_once_with(
        db,
        "plumber",
        "Hyderabad",
        limit=3,
        area="Kukatpally",
    )

    assert result == [
        {
            "name": "Ravi Plumbing",
            "area": "Kukatpally",
            "rating": 4.8,
            "price_min": 300,
            "price_max": 800,
        },
        {
            "name": "Sri Sai Services",
            "area": "Miyapur",
            "rating": 4.5,
            "price_min": 400,
            "price_max": 900,
        },
    ]

    session_factory.assert_called_once_with()
    session_context.__exit__.assert_called_once()


def test_default_searcher_closes_session_when_search_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session_context = MagicMock()
    session_factory = MagicMock(return_value=session_context)

    monkeypatch.setattr(
        search_module,
        "get_session_factory",
        lambda: session_factory,
    )

    search_mock = MagicMock(side_effect=RuntimeError("Database unavailable"))
    monkeypatch.setattr(search_module, "search_providers", search_mock)

    with pytest.raises(RuntimeError, match="Database unavailable"):
        default_provider_searcher("plumber", "Hyderabad", None)

    session_context.__exit__.assert_called_once()
