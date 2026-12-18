import pytest

from app.agent.nodes.extract import rule_based_extract
from app.agent.nodes.split import _keyword_matches, split_services


def test_splits_two_english_services() -> None:
    requests = split_services("Tap leaking and electrician needed")

    assert [request.service for request in requests] == [
        "plumber",
        "electrician",
    ]


def test_splits_two_telugu_services() -> None:
    requests = split_services("కుళాయి లీక్ అవుతోంది మరియు ఎలక్ట్రీషియన్ కావాలి")

    assert [request.service for request in requests] == [
        "plumber",
        "electrician",
    ]


def test_splits_two_hindi_services() -> None:
    requests = split_services("नल लीक हो रहा है और बिजली मिस्त्री चाहिए")

    assert [request.service for request in requests] == [
        "plumber",
        "electrician",
    ]


def test_splits_mixed_script_services() -> None:
    requests = split_services("ట్యాప్ leaking and electrician కావాలి")

    assert [request.service for request in requests] == [
        "plumber",
        "electrician",
    ]


def test_splits_three_services_in_appearance_order() -> None:
    requests = split_services("Painter needed, tap leaking, electrician needed")

    assert [request.service for request in requests] == [
        "painter",
        "plumber",
        "electrician",
    ]


def test_same_service_mentioned_twice_is_not_duplicated() -> None:
    requests = split_services("Tap leaking and pipe broken, electrician needed")

    assert [request.service for request in requests] == [
        "plumber",
        "electrician",
    ]


def test_emergency_applies_only_to_relevant_service() -> None:
    requests = split_services("Tap leaking, sparks from switch")

    assert [request.service for request in requests] == [
        "plumber",
        "electrician",
    ]
    assert [request.urgency for request in requests] == [
        "flexible",
        "emergency",
    ]


def test_emergency_in_service_less_clause_applies_to_services() -> None:
    requests = split_services("Gas smell in kitchen! Need plumber and electrician in Guntur")

    assert [request.service for request in requests] == [
        "plumber",
        "electrician",
    ]
    assert [request.urgency for request in requests] == [
        "emergency",
        "emergency",
    ]
    assert all(request.city == "Guntur" for request in requests)


def test_current_matches_only_electrician() -> None:
    requests = split_services("Current problem")

    assert len(requests) == 1
    assert requests[0].service == "electrician"


def test_water_not_coming_matches_only_water_tanker() -> None:
    requests = split_services("Water not coming")

    assert len(requests) == 1
    assert requests[0].service == "water_tanker"


def test_water_filter_matches_only_ro_service() -> None:
    requests = split_services("Water filter needs repair")

    assert len(requests) == 1
    assert requests[0].service == "ro_service"


def test_shared_city_and_time_window_are_copied() -> None:
    requests = split_services("Tap leaking and electrician needed in Hyderabad this morning")

    assert len(requests) == 2

    for request in requests:
        assert request.city == "Hyderabad"
        assert request.time_window == "morning"
        assert request.area is None


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
    ],
)
def test_empty_or_whitespace_returns_original_extraction(text: str) -> None:
    assert split_services(text) == [rule_based_extract(text)]


def test_no_service_returns_original_extraction() -> None:
    text = "Hello, I need some help"

    assert split_services(text) == [rule_based_extract(text)]


def test_single_service_returns_original_extraction() -> None:
    text = "Tap leaking in Hyderabad"

    assert split_services(text) == [rule_based_extract(text)]


def test_water_not_coming_does_not_create_false_plumber() -> None:
    requests = split_services("Water not coming and electrician needed")

    assert [request.service for request in requests] == [
        "water_tanker",
        "electrician",
    ]


def test_current_does_not_create_false_plumber() -> None:
    requests = split_services("Current problem and tap leaking")

    assert [request.service for request in requests] == [
        "electrician",
        "plumber",
    ]


def test_water_filter_does_not_create_false_water_tanker() -> None:
    requests = split_services("Water filter needs repair and electrician needed")

    assert [request.service for request in requests] == [
        "ro_service",
        "electrician",
    ]


def test_longer_overlapping_keyword_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.agent.nodes.split.SERVICE_KEYWORDS",
        [
            ("plumber", ["tap"]),
            ("water_tanker", ["tap leaking"]),
        ],
    )

    matches = _keyword_matches("tap leaking")

    assert matches == [(0, 11, "water_tanker")]


def test_longer_overlap_wins_regardless_of_keyword_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.agent.nodes.split.SERVICE_KEYWORDS",
        [
            ("water_tanker", ["tap leaking"]),
            ("plumber", ["tap"]),
        ],
    )

    matches = _keyword_matches("tap leaking")

    assert matches == [(0, 11, "water_tanker")]
