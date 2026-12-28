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


@pytest.mark.parametrize(
    "language,evacuation,regulator",
    [
        ("en", "Get everyone out", "gas regulator"),
        ("te", "అందరినీ వెంటనే", "గ్యాస్ రెగ్యులేటర్"),
        ("hi", "सभी लोगों को तुरंत", "गैस रेगुलेटर"),
    ],
)
def test_gas_evacuation_precedes_regulator(language: str, evacuation: str, regulator: str) -> None:
    steps = HAZARDS["gas"][1][language]

    assert len(steps) == 4
    assert evacuation in steps[1]
    assert regulator in steps[2]


@pytest.mark.parametrize("language", ["en", "te", "hi"])
def test_gas_emergency_call_is_from_outside(language: str) -> None:
    final_step = HAZARDS["gas"][1][language][3]

    assert "1906" in final_step

    outside_call_phrases = {
        "en": "Call 1906 (LPG emergency) from outside",
        "te": "బయటకు వెళ్లిన తర్వాత 1906 (LPG అత్యవసర సేవ)కు కాల్ చేయండి",
        "hi": "बाहर पहुंचकर 1906 (LPG आपातकालीन सेवा) पर कॉल करें",
    }

    assert outside_call_phrases[language] in final_step


@pytest.mark.parametrize(
    "language,evacuation",
    [
        ("en", "get everyone out"),
        ("te", "అందరినీ బయటకు తీసుకెళ్లి"),
        ("hi", "सभी को बाहर निकालें"),
    ],
)
def test_electric_evacuation_and_call_101_come_first(language: str, evacuation: str) -> None:
    first_step = HAZARDS["electric"][1][language][0]

    assert evacuation in first_step
    assert "101" in first_step
