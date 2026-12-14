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
    assert r.urgency is None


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
        # Telugu emergencies
        "గ్యాస్ లీక్ అవుతోంది",
        "ఇంట్లో మంటలు చెలరేగాయి",
        "ఇంట్లో పొగ నిండిపోయింది",
        # Hindi emergencies
        "घर में गैस लीक हो रही है",
        "घर में आग लग गई है",
        "कमरे में धुआँ भर गया है",
        "कमरे में धुआं भर गया है",
        "घर में करंट का झटका लगा",
        "बाढ़ का पानी घर में घुस गया है",
    ],
)
def test_emergency_urgency(message: str) -> None:
    result = rule_based_extract(message)

    assert result.urgency == "emergency"


@pytest.mark.parametrize(
    "message",
    [
        # Telugu normal requests
        "మా ఇంట్లో కరెంట్ లేదు, ఎలక్ట్రీషియన్ కావాలి",
        "మా ఇంట్లో కుళాయి లీక్ అవుతోంది, ప్లంబర్ కావాలి",
        # Hindi normal requests
        "घर में बिजली नहीं है, बिजली मिस्त्री चाहिए",
        "नल टपक रहा है, प्लंबर चाहिए",
    ],
)
def test_normal_requests_are_not_emergencies(message: str) -> None:
    result = rule_based_extract(message)

    assert result.urgency != "emergency"


def test_very_long_input_does_not_crash() -> None:
    message = "I need a plumber in Hyderabad. " + "The water pipe is leaking. " * 100

    result = rule_based_extract(message)

    assert len(result.problem) <= 200


@pytest.mark.parametrize(
    ("message", "expected_service"),
    [
        ("నాకు నీటి ట్యాంకర్ కావాలి", "water_tanker"),
        ("ఎలక్ట్రీషియన్ కావాలి", "electrician"),
        ("మా ఇంట్లో ప్లంబర్ కావాలి", "plumber"),
        ("నాకు కుళాయి లీక్ అవుతోంది", "plumber"),
        ("కుళాయి లీక్ అవుతోంది", "plumber"),
        ("ఏసీ మరమ్మత్తు చేయాలి", "ac_repair"),
        ("వడ్రంగి కావాలి", "carpenter"),
        ("వంటగదిలో బొద్దింకలు ఉన్నాయి", "pest_control"),
        ("వాషింగ్ మెషిన్ పని చేయడం లేదు", "appliance_repair"),
        ("వాటర్ ఫిల్టర్ మారాలి", "ro_service"),
        ("ఇల్లు శుభ్రం చేయాలి", "house_cleaning"),
        ("పెయింటర్‌ని పిలవాలి", "painter"),
    ],
)
def test_telugu_native_service_keywords(message: str, expected_service: str) -> None:
    result = rule_based_extract(message)

    assert result.service == expected_service


@pytest.mark.parametrize(
    ("message", "expected_service"),
    [
        ("मुझे पानी का टैंकर चाहिए", "water_tanker"),
        ("मुझे बिजली मिस्त्री चाहिए", "electrician"),
        ("घर में प्लंबर चाहिए", "plumber"),
        ("नल टपक रहा है", "plumber"),
        ("बाथरूम का नल खराब है", "plumber"),
        ("एसी मरम्मत करवानी है", "ac_repair"),
        ("मुझे बढ़ई चाहिए", "carpenter"),
        ("रसोई में कॉकरोच हो गए हैं", "pest_control"),
        ("फ्रिज ठंडा नहीं हो रहा", "appliance_repair"),
        ("पानी का फिल्टर बदलना है", "ro_service"),
        ("झाड़ू पोछा करवाना है", "house_cleaning"),
        ("दीवारों पर पेंट करवाना है", "painter"),
        (
            "विजयवाड़ा में मेरे घर की रसोई में बहुत सारे कॉकरोच हैं। मुझे पेस्ट कंट्रोल की सेवा चाहिए।",
            "pest_control",
        ),
    ],
)
def test_hindi_native_service_keywords(message: str, expected_service: str) -> None:
    result = rule_based_extract(message)

    assert result.service == expected_service


@pytest.mark.parametrize(
    "message",
    ["मुझे आगे जाना है", "आगे की सड़क पर जाना है", "हम आगरा जा रहे हैं"],
)
def test_hindi_aage_is_not_emergency(message: str) -> None:
    result = rule_based_extract(message)

    assert result.urgency != "emergency"


@pytest.mark.parametrize("message", ["घर में आग लग गई है", "भयंकर आग फैल रही है"])
def test_hindi_fire_is_emergency(message: str) -> None:
    result = rule_based_extract(message)

    assert result.urgency == "emergency"


@pytest.mark.parametrize(
    "message",
    [
        "Hello! How are you doing today?",
        "Thank you so much for your help.",
        "What is the capital of Japan?",
        "హలో! ఎలా ఉన్నారు?",
        "మీ సహాయానికి చాలా ధన్యవాదాలు.",
        "భారతదేశ రాజధాని ఏది?",
        "नमस्ते! आप कैसे हैं?",
        "आपकी मदद के लिए बहुत धन्यवाद.",
        "भारत की राजधानी क्या है?",
        "Hi anna, ఎలా ఉన్నారు?",
        "Thanks చాలా సహాయం చేశారు.",
        "Tomorrow weather ఎలా ఉంటుంది?",
    ],
)
def test_non_service_messages_have_no_urgency(message: str) -> None:
    result = rule_based_extract(message)

    assert result.service == "unknown"
    assert result.urgency is None


@pytest.mark.parametrize(
    ("message", "expected_urgency"),
    [
        ("I need a plumber in Hyderabad", "flexible"),
        ("I need a plumber today in Hyderabad", "today"),
        ("घर में गैस लीक हो रही है", "emergency"),
        ("घर में आग लग गई है", "emergency"),
        ("घर में करंट का झटका लगा", "emergency"),
    ],
)
def test_genuine_service_and_hazard_urgency(
    message: str,
    expected_urgency: str,
) -> None:
    result = rule_based_extract(message)

    assert result.urgency == expected_urgency
