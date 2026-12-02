from app.agent.nodes.extract import extract_details_node, rule_based_extract
from app.agent.schemas import ServiceRequest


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


def test_hindi_keyword_variants() -> None:
    carpenter = rule_based_extract("Guntur mein almari repair ke liye carpenter chahiye, aaj hi.")
    assert carpenter.service == "carpenter"
    assert carpenter.city == "Guntur"
    assert carpenter.urgency == "today"

    pest_control = rule_based_extract("गुंटूर में मेरे घर में बहुत कॉकरोच हैं।")
    assert pest_control.service == "pest_control"
    assert pest_control.city == "Guntur"


def test_hindi_visakhapatnam_city_is_preserved() -> None:
    def fake_extractor(text: str) -> ServiceRequest:
        return ServiceRequest(service="ac_repair", city="Visakhapatnam")

    for spelling in ("विशाखापत्तनम", "विशाखापट्टनम"):
        result = extract_details_node(
            {"message": f"{spelling} में मेरा एसी ठंडा नहीं कर रहा है।"},
            fake_extractor,
        )
        assert result["request"].city == "Visakhapatnam"


def test_llm_cannot_infer_city_from_locality() -> None:
    message = "Washing machine stopped spinning, need repair today in Patamata."

    def fake_extractor(text: str) -> ServiceRequest:
        request = rule_based_extract(text)
        return request.model_copy(
            update={
                "service": "appliance_repair",
                "urgency": "today",
                "city": "Vijayawada",
            }
        )

    result = extract_details_node(
        {"message": message},
        fake_extractor,
    )
    assert result["request"].service == "appliance_repair"
    assert result["request"].urgency == "today"
    assert result["request"].city is None
