from app.agent.nodes.extract import extract_details_node, rule_based_extract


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


def test_hindi_carpenter_and_vijayawada_pest_control() -> None:
    carpenter = rule_based_extract(
        "Tirupati mein mere ghar ka lakdi ka darwaza toot gaya hai. "
        "Ek carpenter bhej dijiye, aaj hi kaam karwana hai."
    )
    assert carpenter.service == "carpenter"
    assert carpenter.city == "Tirupati"
    assert carpenter.urgency == "today"

    pest_control = rule_based_extract(
        "विजयवाड़ा में मेरे घर की रसोई में बहुत सारे कॉकरोच हैं। मुझे पेस्ट कंट्रोल की सेवा चाहिए।"
    )
    assert pest_control.service == "pest_control"
    assert pest_control.city == "Vijayawada"


def test_llm_cannot_infer_city_from_locality() -> None:
    message = "Washing machine stopped spinning, need repair today in Patamata."

    def fake_extractor(text: str):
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
