import pytest

from app.agent.nodes.intent import classify_intent, classify_intent_node


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        # English greetings
        ("Hi", "greeting"),
        ("Hello there", "greeting"),
        ("Good morning", "greeting"),
        # Telugu greetings
        ("నమస్కారం", "greeting"),
        ("నమస్తే", "greeting"),
        ("హలో", "greeting"),
        # Hindi greetings
        ("नमस्ते", "greeting"),
        ("नमस्कार", "greeting"),
        ("प्रणाम", "greeting"),
        # Romanized greetings
        ("Namaskaram", "greeting"),
        ("Namaste", "greeting"),
        ("Hello anna", "greeting"),
        # English thanks
        ("Thank you", "thanks"),
        ("Thanks a lot", "thanks"),
        ("Many thanks", "thanks"),
        # Telugu thanks
        ("ధన్యవాదాలు", "thanks"),
        ("కృతజ్ఞతలు", "thanks"),
        ("చాలా థాంక్స్", "thanks"),
        # Hindi thanks
        ("धन्यवाद", "thanks"),
        ("शुक्रिया", "thanks"),
        ("बहुत धन्यवाद", "thanks"),
        # Romanized thanks
        ("Dhanyavadalu", "thanks"),
        ("Shukriya", "thanks"),
        ("Bahut shukriya", "thanks"),
        # English other
        ("What is the weather?", "other"),
        ("Tell me a joke", "other"),
        ("Who are you?", "other"),
        # Telugu other
        ("వాతావరణం ఎలా ఉంది?", "other"),
        ("ఈ రోజు వార్తలు ఏమిటి?", "other"),
        ("ఒక జోక్ చెప్పండి", "other"),
        # Hindi other
        ("आज मौसम कैसा है?", "other"),
        ("आज की खबरें क्या हैं?", "other"),
        ("एक मजाक सुनाओ", "other"),
        # Romanized other
        ("Aaj mausam kaisa hai", "other"),
        ("Weather ela undi", "other"),
        ("Mujhe ek joke sunao", "other"),
        # English service requests
        ("I need a plumber", "service_request"),
        ("Send an electrician", "service_request"),
        ("My AC is not cooling", "service_request"),
        # Telugu service requests
        ("నాకు ప్లంబర్ కావాలి", "service_request"),
        ("ఎలక్ట్రీషియన్ కావాలి", "service_request"),
        ("మా ఇంట్లో ఏసీ పనిచేయడం లేదు", "service_request"),
        # Hindi service requests
        ("मुझे प्लंबर चाहिए", "service_request"),
        ("बिजली मिस्त्री चाहिए", "service_request"),
        ("मेरा एसी खराब है", "service_request"),
        # Romanized service requests
        ("Naku plumber kavali", "service_request"),
        ("Mujhe bijli mistri chahiye", "service_request"),
        ("Ghar ki safai karwani hai", "service_request"),
        # Mixed-script emergency messages
        ("Hi, ఇంట్లో fire ఉంది", "service_request"),
        ("నాకు electric shock తగిలింది", "service_request"),
        ("घर में आग लगी है please help", "service_request"),
        # Romanized emergencies
        ("Ghar mein aag lagi hai", "service_request"),
        ("Naku current shock tagilindi", "service_request"),
        ("Gas leak ho raha hai", "service_request"),
        # Uncertain messages default to service requests
        ("Can someone help me?", "service_request"),
        ("Hello అన్నా", "greeting"),
        ("I need plumber, నాకు కావాలి", "service_request"),
    ],
)
def test_classify_intent(message: str, expected: str) -> None:
    assert classify_intent(message) == expected


@pytest.mark.parametrize("message", ["", " ", "\t", "\n", "   \t\n"])
def test_empty_messages_return_other(message: str) -> None:
    assert classify_intent(message) == "other"


def test_emergency_takes_priority_over_greeting() -> None:
    assert classify_intent("Hi, there is a fire") == "service_request"


def test_emergency_takes_priority_over_thanks() -> None:
    assert classify_intent("Thank you, but there is a gas leak") == "service_request"


def test_intent_node_updates_agent_state() -> None:
    result = classify_intent_node({"message": "Hello"})
    assert result == {"intent": "greeting"}


def test_intent_node_handles_missing_message() -> None:
    result = classify_intent_node({})
    assert result == {"intent": "other"}


def test_current_weather_is_other() -> None:
    assert classify_intent("What is the current weather?") == "other"
