import pytest

from app.agent.nodes.manage import (
    BOOKING_ACTION_REPLIES,
    booking_action_reply,
    detect_booking_action,
)


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        # English cancellation
        ("Cancel my plumber booking", "cancel"),
        ("Please cancel my booking", "cancel"),
        ("I want to cancel the appointment", "cancel"),
        ("Call off my booking", "cancel"),
        ("delete my booking", "cancel"),
        ("delete booking", "cancel"),
        # Telugu cancellation
        ("నా బుకింగ్ రద్దు చేయండి", "cancel"),
        ("నా బుకింగ్‌ను రద్దు చేయండి", "cancel"),
        ("బుకింగ్ క్యాన్సిల్ చేయండి", "cancel"),
        ("నా booking raddu cheyyandi", "cancel"),
        ("నా బుకింగ్ క్యాన్సల్ చేయండి", "cancel"),
        # Hindi cancellation
        ("मेरी बुकिंग रद्द कर दो", "cancel"),
        ("मेरा बुकिंग कैंसल करो", "cancel"),
        ("बुकिंग रद्द करना है", "cancel"),
        ("meri booking cancel karo", "cancel"),
        ("मेरी बुकिंग कैंसिल कर दो", "cancel"),
        # A "not" elsewhere in the message must not hide the cancellation
        ("प्लंबर नहीं आया, मेरी बुकिंग रद्द कर दो", "cancel"),
        ("मुझे नहीं चाहिए, बुकिंग रद्द कर दो", "cancel"),
        ("booking cancel kar do, plumber nahi aaya", "cancel"),
        ("బుకింగ్ రద్దు చేయండి, నాకు వద్దు", "cancel"),
        ("I don't need the plumber anymore, cancel my booking", "cancel"),
        # English rescheduling
        ("Reschedule my plumber booking", "reschedule"),
        ("Change my booking date", "reschedule"),
        ("Postpone my appointment", "reschedule"),
        ("Move my booking to tomorrow", "reschedule"),
        ("change my plumber booking to 5 pm", "reschedule"),
        # Telugu rescheduling
        ("నా బుకింగ్ తేదీ మార్చండి", "reschedule"),
        ("బుకింగ్ సమయం మార్చండి", "reschedule"),
        ("నా booking date marchu", "reschedule"),
        ("నా booking reschedule cheyyandi", "reschedule"),
        # Hindi rescheduling
        ("मेरी बुकिंग की तारीख बदल दो", "reschedule"),
        ("बुकिंग का समय बदलना है", "reschedule"),
        ("मेरी बुकिंग रीशेड्यूल करो", "reschedule"),
        ("meri booking reschedule karo", "reschedule"),
        # English status
        ("What is my booking status?", "status"),
        ("Where is my booking?", "status"),
        ("When will my booking arrive?", "status"),
        ("Please check my booking", "status"),
        ("status of my booking", "status"),
        ("show my booking details", "status"),
        ("any update on my booking?", "status"),
        # Telugu status
        ("నా బుకింగ్ ఎక్కడ ఉంది?", "status"),
        ("నా బుకింగ్ ఎప్పుడు వస్తుంది?", "status"),
        ("బుకింగ్ స్థితి చెప్పండి", "status"),
        ("na booking eppudu", "status"),
        # Hindi status
        ("मेरी बुकिंग कब आएगी?", "status"),
        ("मेरी बुकिंग कहाँ है?", "status"),
        ("बुकिंग की स्थिति बताइए", "status"),
        ("meri booking kab aayegi", "status"),
    ],
)
def test_detect_booking_action(message: str, expected: str) -> None:
    assert detect_booking_action(message) == expected


@pytest.mark.parametrize(
    "message",
    [
        "",
        "Hello",
        "Good morning",
        "Thank you",
        "Need a plumber tomorrow",
        "I need an electrician today",
        "నా ఇంట్లో ప్లంబర్ కావాలి",
        "మార్చండి",
        "ట్యాప్ మార్చాలి",
        "पंखा बदल दो",
        "What services do you provide?",
        "I want to book a plumber",
        "plumber kavali, eppudu vastaru?",
        "प्लंबर चाहिए, कब आएगा?",
        "gas leak, when will the technician arrive",
        "need a plumber to move it to the other wall",
        "remove the old tap and change it",
        "gas leak, remove the cylinder and change the regulator",
        "don't cancel my booking",
        "నా బుకింగ్",
        "मेरी बुकिंग",
    ],
)
def test_non_booking_messages_return_none(message: str) -> None:
    assert detect_booking_action(message) is None


@pytest.mark.parametrize(
    "message",
    [
        "Cancel my booking and move it to tomorrow",
        "Please cancel and reschedule my booking",
        "cancel and move it to tomorrow",
        "don't cancel my booking, move it to tomorrow",
        "నా బుకింగ్ రద్దు చేసి రేపటికి మార్చండి",
        "मेरी बुकिंग रद्द करके कल के लिए बदल दो",
    ],
)
def test_reschedule_takes_priority_over_cancel(message: str) -> None:
    assert detect_booking_action(message) == "reschedule"


@pytest.mark.parametrize(
    "message",
    [
        "Don't cancel my booking",
        "don’t cancel my booking",
        "Do not cancel my booking",
        "I don't want to cancel my booking",
        "मेरी बुकिंग रद्द मत करो",
        "मेरी बुकिंग कैंसल मत करो",
        "నా బుకింగ్ రద్దు చేయవద్దు",
        "నా బుకింగ్ క్యాన్సల్ చేయవద్దు",
        "meri booking cancel nahi karna",
        "मेरी बुकिंग रद्द न करें",
        "मेरी बुकिंग रद्द न करो",
        "mat cancel karo meri booking",
        "meri booking cancel na karo",
        "నా బుకింగ్ రద్దు చేయకండి",
        "నా బుకింగ్ రద్దు చెయ్యొద్దు",
        "naa booking cancel cheyyoddu",
        "please don't call off my booking",
    ],
)
def test_negated_cancellation_returns_none(message: str) -> None:
    assert detect_booking_action(message) is None


@pytest.mark.parametrize(
    ("action", "language", "expected"),
    [
        (
            "cancel",
            "en",
            "I can help cancel your booking. Shall I proceed?",
        ),
        (
            "cancel",
            "te",
            "మీ బుకింగ్‌ను రద్దు చేయడంలో సహాయం చేస్తాను. కొనసాగించనా?",
        ),
        (
            "cancel",
            "hi",
            "मैं आपकी बुकिंग रद्द करने में मदद कर सकता हूँ। क्या आगे बढ़ूँ?",
        ),
        (
            "reschedule",
            "en",
            "I can help reschedule your booking. What date and time would you prefer?",
        ),
        (
            "reschedule",
            "te",
            "మీ బుకింగ్ సమయాన్ని మార్చడంలో సహాయం చేస్తాను. మీకు ఏ తేదీ, సమయం కావాలి?",
        ),
        (
            "reschedule",
            "hi",
            "मैं आपकी बुकिंग का समय बदलने में मदद कर सकता हूँ। आप कौन सी तारीख और समय चाहेंगे?",
        ),
        (
            "status",
            "en",
            "I can help check your booking status.",
        ),
        (
            "status",
            "te",
            "మీ బుకింగ్ స్థితిని తెలుసుకోవడంలో సహాయం చేస్తాను.",
        ),
        (
            "status",
            "hi",
            "मैं आपकी बुकिंग की स्थिति जानने में मदद कर सकता हूँ।",
        ),
    ],
)
def test_booking_action_replies(
    action: str,
    language: str,
    expected: str,
) -> None:
    assert booking_action_reply(action, language) == expected


@pytest.mark.parametrize(
    "action",
    ["cancel", "reschedule", "status"],
)
def test_mixed_language_uses_english_reply(action: str) -> None:
    assert booking_action_reply(action, "mixed") == (BOOKING_ACTION_REPLIES[action]["en"])


def test_all_actions_have_replies_in_three_languages() -> None:
    for action in ("cancel", "reschedule", "status"):
        assert set(BOOKING_ACTION_REPLIES[action]) == {"en", "te", "hi"}
