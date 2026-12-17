"""Tests for multilingual spoken confirmation detection."""

from typing import Literal

import pytest

from app.voice.confirm import parse_confirmation


@pytest.mark.parametrize(
    "text",
    ["yes", "yeah", "yep", "ok", "okay", "sure"],
)
def test_english_yes(text: str) -> None:
    assert parse_confirmation(text) == "yes"


@pytest.mark.parametrize("text", ["no", "nope", "nah"])
def test_english_no(text: str) -> None:
    assert parse_confirmation(text) == "no"


@pytest.mark.parametrize(
    "text",
    ["avunu", "sare", "avunandi", "అవును", "సరే", "అవునండి"],
)
def test_telugu_yes(text: str) -> None:
    assert parse_confirmation(text) == "yes"


@pytest.mark.parametrize(
    "text",
    ["ledu", "vaddu", "kadu", "లేదు", "వద్దు", "కాదు"],
)
def test_telugu_no(text: str) -> None:
    assert parse_confirmation(text) == "no"


@pytest.mark.parametrize(
    "text",
    ["haan", "han", "haanji", "हाँ", "हां", "ठीक"],
)
def test_hindi_yes(text: str) -> None:
    assert parse_confirmation(text) == "yes"


@pytest.mark.parametrize(
    "text",
    ["nahi", "nahin", "नहीं", "नही"],
)
def test_hindi_no(text: str) -> None:
    assert parse_confirmation(text) == "no"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("YES!", "yes"),
        ("  Okay  ", "yes"),
        ("NO!!!", "no"),
        ("AVUNU", "yes"),
        ("NAHI", "no"),
        ("అవును!", "yes"),
        ("नहीं।", "no"),
        ("हाँ।", "yes"),
    ],
)
def test_case_punctuation_and_whitespace(
    text: str,
    expected: Literal["yes", "no"],
) -> None:
    assert parse_confirmation(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("haan book it", "yes"),
        ("avunu please book it", "yes"),
        ("అవును, book it", "yes"),
        ("हाँ, please confirm", "yes"),
        ("yes please confirm the booking", "yes"),
        ("no, cancel it", "no"),
        ("vaddu cancel the booking", "no"),
        ("వద్దు, cancel it", "no"),
        ("nahi please cancel", "no"),
        ("नहीं, cancel it", "no"),
    ],
)
def test_mixed_sentences(
    text: str,
    expected: Literal["yes", "no"],
) -> None:
    assert parse_confirmation(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "yes and no",
        "haan nahi",
        "avunu vaddu",
        "అవును వద్దు",
        "हाँ नहीं",
        "yes ledu",
        "haan no",
        "అవును नहीं",
        "yes/no",
    ],
)
def test_conflicting_answers(text: str) -> None:
    assert parse_confirmation(text) is None


@pytest.mark.parametrize(
    "text",
    [
        "",
        " ",
        "\t\n",
        "?!...",
        "maybe",
        "I am not certain about the booking",
        "please wait",
        "123",
        "తెలియదు",
        "पता",
    ],
)
def test_unclear_answers(text: str) -> None:
    assert parse_confirmation(text) is None


@pytest.mark.parametrize(
    "text",
    ["know", "yesterday", "nobody", "notebook", "okayish"],
)
def test_partial_words_do_not_match(text: str) -> None:
    assert parse_confirmation(text) is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("yes yes", "yes"),
        ("no no", "no"),
        ("haan yes avunu", "yes"),
        ("nahi no vaddu", "no"),
    ],
)
def test_repeated_confirmations(
    text: str,
    expected: Literal["yes", "no"],
) -> None:
    assert parse_confirmation(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "I am not sure",
        "not okay",
        "not ok",
        "I am not certain",
        "I don't know",
        "I do not know",
        "पता नहीं",
        "पता नही",
        "pata nahi",
        "pata nahin",
        "తెలియదు",
        "teliyadu",
    ],
)
def test_ambiguous_phrases(text: str) -> None:
    assert parse_confirmation(text) is None


@pytest.mark.parametrize(
    "text",
    ["ha", "ha ha", "ha ha ha", "ना"],
)
def test_ambiguous_confirmation_words(text: str) -> None:
    assert parse_confirmation(text) is None


@pytest.mark.parametrize(
    "text",
    [
        "no problem",
        "no problem, book it",
        "sure, no problem",
        "NO PROBLEM!",
        "problem ledu",
        "problem ledu, book it",
        "ప్రాబ్లమ్ లేదు",
        "हाँ, कर दो ना",
        "theek hai",
        "haan ji",
        "हाँ जी",
        "हां जी",
        "avunandi please book it",
        "haanji please confirm",
        "theek hai, book it",
        "no problem, no problem",
    ],
)
def test_affirmative_phrases(text: str) -> None:
    assert parse_confirmation(text) == "yes"


@pytest.mark.parametrize(
    "text",
    [
        "no problem, no",
        "no, no problem",
        "problem ledu vaddu",
        "theek hai nahi",
        "haanji no",
        "avunandi vaddu",
        "not no problem",
        "not theek hai",
        "I am not sure, no problem",
        "पता नहीं, हाँ",
    ],
)
def test_phrase_conflicts_and_uncertainty(text: str) -> None:
    assert parse_confirmation(text) is None


@pytest.mark.parametrize(
    "text",
    [
        "not yes",
        "not really sure",
        "I don't know, okay",
        "I do not know, yes",
        "I am not certain, yes",
        "maybe yes",
        "maybe no",
        "perhaps yes",
        "తెలియదు yes",
        "teliyadu okay",
    ],
)
def test_uncertainty_overrides_confirmation(text: str) -> None:
    assert parse_confirmation(text) is None


@pytest.mark.parametrize(
    "text",
    [
        "no no problem problem",
        "problem problem ledu ledu",
    ],
)
def test_phrase_matching_does_not_join_tokens(text: str) -> None:
    assert parse_confirmation(text) is None
