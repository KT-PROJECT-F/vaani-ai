import pytest

from app.agent.nodes.safety import HAZARDS, safety_check_node
from app.agent.schemas import ServiceRequest


@pytest.mark.parametrize(
    "hazard,language,message",
    [
        ("gas", "en", "gas leak"),
        ("gas", "te", "గ్యాస్ లీక్"),
        ("gas", "hi", "गैस लीक"),
        ("electric", "en", "spark"),
        ("electric", "te", "షాక్"),
        ("electric", "hi", "shock लगा"),
        ("electric", "te", "స్విచ్ బోర్డు దగ్గర నిప్పురవ్వలు వస్తున్నాయి"),
        ("electric", "te", "వైర్ తాకినప్పుడు షాక్ కొట్టింది"),
        ("electric", "hi", "स्विच बोर्ड से चिंगारी निकल रही है"),
        ("electric", "hi", "खुले तार से बिजली का झटका लगा"),
    ],
)
def test_safety_steps_match_language(hazard: str, language: str, message: str) -> None:
    result = safety_check_node(
        {
            "message": message,
            "language": language,
            "request": ServiceRequest(),
        }
    )

    assert result["safety_steps"] == HAZARDS[hazard][1][language]
    assert len(result["safety_steps"]) == 4
    assert result["request"].urgency == "emergency"


@pytest.mark.parametrize("hazard", ["gas", "electric"])
@pytest.mark.parametrize("language", ["mixed", None])
def test_safety_falls_back_to_english(hazard: str, language: str | None) -> None:
    state = {
        "message": "gas leak" if hazard == "gas" else "spark",
        "request": ServiceRequest(),
    }
    if language is not None:
        state["language"] = language

    result = safety_check_node(state)

    assert result["safety_steps"] == HAZARDS[hazard][1]["en"]


@pytest.mark.parametrize("hazard", ["gas", "electric"])
def test_missing_translation_falls_back_to_english(
    hazard: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    words, translations = HAZARDS[hazard]
    incomplete = {key: value for key, value in translations.items() if key != "te"}

    monkeypatch.setitem(HAZARDS, hazard, (words, incomplete))

    result = safety_check_node(
        {
            "message": "gas leak" if hazard == "gas" else "spark",
            "language": "te",
            "request": ServiceRequest(),
        }
    )

    assert result["safety_steps"] == translations["en"]


@pytest.mark.parametrize(
    "hazard,language,number",
    [
        ("gas", "en", "1906"),
        ("gas", "te", "1906"),
        ("gas", "hi", "1906"),
        ("electric", "en", "101"),
        ("electric", "te", "101"),
        ("electric", "hi", "101"),
    ],
)
def test_emergency_numbers_in_all_translations(hazard: str, language: str, number: str) -> None:
    steps = HAZARDS[hazard][1][language]
    assert any(number in step for step in steps)


@pytest.mark.parametrize(
    "language,message",
    [
        ("te", "మా ఇంట్లో కరెంట్ రావడం లేదు"),
        ("hi", "मेरे घर में बिजली नहीं आ रही है"),
    ],
)
def test_ordinary_power_problem_does_not_trigger_safety(language: str, message: str) -> None:
    result = safety_check_node(
        {
            "message": message,
            "language": language,
            "request": ServiceRequest(),
        }
    )

    assert result["safety_steps"] == []
    assert "request" not in result
