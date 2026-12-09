import pytest

from app.agent.nodes.extract import rule_based_extract


def test_english_sample() -> None:
    r = rule_based_extract(
        "My kitchen sink is leaking badly and water is all over the floor. "
        "I need a plumber urgently this evening at Benz Circle, Vijayawada."
    )
    assert r.service == "plumber"
    assert r.city == "Vijayawada"
    assert r.urgency == "today"
    assert r.time_window == "evening"


def test_telugu_sample() -> None:
    r = rule_based_extract("మా ఇంట్లో కరెంట్ పోయింది, ఫ్యూజ్ ఎగిరిపోయింది. ఒక ఎలక్ట్రీషియన్‌ని గుంటూరుకి పంపండి, ఈరోజే కావాలి.")
    assert r.service == "electrician"
    assert r.city == "Guntur"
    assert r.urgency == "today"


def test_mixed_sample() -> None:
    r = rule_based_extract(
        "Ghar mein paani nahi aa raha, please ek water tanker bhej do jaldi, Madhapur, Hyderabad."
    )
    assert r.service == "water_tanker"
    assert r.city == "Hyderabad"
    assert r.urgency == "today"


def test_word_boundaries() -> None:
    r = rule_based_extract("I know my account details are correct.")
    assert r.service == "unknown"
    assert r.urgency == "flexible"


def test_missing_city() -> None:
    r = rule_based_extract("Need an electrician")
    assert r.missing_fields() == ["city"]


@pytest.mark.parametrize("message", ["", "   ", "\n\t"])
def test_empty_or_whitespace_input(message: str) -> None:
    result = rule_based_extract(message)

    assert result.service == "unknown"
    assert result.problem == ""


def test_unsupported_city_returns_none() -> None:
    result = rule_based_extract("I need a plumber in Mumbai")

    assert result.city is None


def test_unsupported_service_returns_unknown() -> None:
    result = rule_based_extract("I need a piano tuner in Hyderabad")

    assert result.service == "unknown"


def test_telugu_script_extraction() -> None:
    result = rule_based_extract("విజయవాడలో ప్లంబర్ కావాలి")

    assert result.service == "plumber"
    assert result.city == "Vijayawada"


@pytest.mark.xfail(
    strict=True,
    reason="Rule-based extraction does not currently recognize Devanagari service keywords",
)
def test_devanagari_extraction() -> None:
    result = rule_based_extract("हैदराबाद में पानी का टैंकर चाहिए")

    assert result.service == "water_tanker"
    assert result.city == "Hyderabad"


def test_romanized_mixed_extraction() -> None:
    result = rule_based_extract("Guntur lo plumber kavali")

    assert result.service == "plumber"
    assert result.city == "Guntur"


@pytest.mark.parametrize(
    "message",
    [
        "There is a gas leak in my kitchen",
        "Someone got current shock at home",
    ],
)
def test_emergency_urgency(message: str) -> None:
    result = rule_based_extract(message)

    assert result.urgency == "emergency"


def test_very_long_input_does_not_crash() -> None:
    message = "I need a plumber in Hyderabad. " + "The water pipe is leaking. " * 100

    result = rule_based_extract(message)

    assert len(result.problem) <= 200
