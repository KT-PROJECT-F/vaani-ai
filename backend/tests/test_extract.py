from app.agent.nodes.extract import rule_based_extract


def test_hindi_service_and_city() -> None:
    pest = rule_based_extract(
        "विजयवाड़ा में मेरे घर की रसोई में बहुत सारे कॉकरोच हैं। मुझे पेस्ट कंट्रोल की सेवा चाहिए।"
    )
    assert pest.service == "pest_control"
    assert pest.city == "Vijayawada"

    ac = rule_based_extract("विशाखापत्तनम में मेरा एसी ठंडा नहीं कर रहा है। कृपया आज ही कोई टेक्नीशियन भेजें।")
    assert ac.service == "ac_repair"
    assert ac.city == "Visakhapatnam"
    assert ac.urgency == "today"


def test_telugu_time_windows() -> None:
    morning = rule_based_extract("విజయవాడలో రేపు ఉదయం plumber పంపండి.")
    assert morning.time_window == "morning"
    assert morning.urgency == "flexible"

    evening = rule_based_extract("గుంటూరులో ఈరోజు సాయంత్రం ప్లంబర్‌ను పంపించండి.")
    assert evening.time_window == "evening"
    assert evening.urgency == "today"


def test_hindi_time_windows_and_areas() -> None:
    result = rule_based_extract(
        "हैदराबाद में कमल नगर के पास house cleaning करवानी है। कल सुबह कोई भेज दीजिए।"
    )
    assert result.area == "कमल नगर"
    assert result.time_window == "morning"
    assert result.urgency == "flexible"


def test_mixed_language_area_and_time() -> None:
    result = rule_based_extract(
        "Guntur lo Brodipet area ki plumber kavali, afternoon lo pampinchandi."
    )
    assert result.city == "Guntur"
    assert result.area == "Brodipet"
    assert result.time_window == "afternoon"


def test_telugu_immediate_request() -> None:
    result = rule_based_extract("హైదరాబాద్‌లో మా ఇంటికి వాటర్ ట్యాంకర్ కావాలి. ఇప్పుడే పంపించండి.")
    assert result.service == "water_tanker"
    assert result.urgency == "today"
    assert result.time_window == "now"


def test_emergency_without_service() -> None:
    result = rule_based_extract(
        "తిరుపతిలో Clock Tower Road దగ్గర మా ఇంటి వంటగదిలో fire వచ్చింది. వెంటనే సహాయం కావాలి."
    )
    assert result.service == "unknown"
    assert result.urgency == "emergency"
    assert result.area == "Clock Tower Road"


def test_carpenter_wooden_cupboard() -> None:
    result = rule_based_extract(
        "Vijayawada lo Sunrise Nagar daggara wooden cupboard repair cheyyali."
    )
    assert result.service == "carpenter"
    assert result.area == "Sunrise Nagar"


def test_hindi_water_tanker() -> None:
    result = rule_based_extract(
        "विशाखापत्तनम में नीलम लेआउट में पानी नहीं आ रहा है। अभी water tanker भेज दीजिए।"
    )
    assert result.service == "water_tanker"
    assert result.city == "Visakhapatnam"
    assert result.area == "नीलम लेआउट"
    assert result.time_window == "now"
    assert result.urgency == "today"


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


def test_telugu_immediate_service_is_not_emergency() -> None:
    result = rule_based_extract("గుంటూరులో వెంటనే plumber పంపండి.")
    assert result.service == "plumber"
    assert result.urgency == "today"
    assert result.time_window == "now"


def test_telugu_fire_is_emergency() -> None:
    result = rule_based_extract("హైదరాబాద్‌లో ఇంట్లో మంటలు వచ్చాయి. వెంటనే సహాయం కావాలి.")
    assert result.urgency == "emergency"
