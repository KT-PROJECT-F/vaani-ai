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
        # Telugu cancellation
        ("నా బుకింగ్ రద్దు చేయండి", "cancel"),
        ("నా బుకింగ్‌ను రద్దు చేయండి", "cancel"),
        ("బుకింగ్ క్యాన్సిల్ చేయండి", "cancel"),
        ("నా booking raddu cheyyandi", "cancel"),
        # Hindi cancellation
        ("मेरी बुकिंग रद्द कर दो", "cancel"),
        ("मेरा बुकिंग कैंसल करो", "cancel"),
        ("बुकिंग रद्द करना है", "cancel"),
        ("meri booking cancel karo", "cancel"),
        # English rescheduling
        ("Reschedule my plumber booking", "reschedule"),
        ("Change my booking date", "reschedule"),
        ("Postpone my appointment", "reschedule"),
        ("Move my booking to tomorrow", "reschedule"),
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
        "मुझे प्लंबर चाहिए",
        "What services do you provide?",
        "I want to book a plumber",
    ],
)
def test_non_booking_messages_return_none(message: str) -> None:
    assert detect_booking_action(message) is None


@pytest.mark.parametrize(
    "message",
    [
        "Cancel my booking and move it to tomorrow",
        "Please cancel and reschedule my booking",
        "నా బుకింగ్ రద్దు చేసి రేపటికి మార్చండి",
        "मेरी बुकिंग रद्द करके कल के लिए बदल दो",
    ],
)
def test_reschedule_takes_priority_over_cancel(message: str) -> None:
    assert detect_booking_action(message) == "reschedule"


@pytest.mark.parametrize(
    ("action", "language"),
    [
        ("cancel", "en"),
        ("cancel", "te"),
        ("cancel", "hi"),
        ("reschedule", "en"),
        ("reschedule", "te"),
        ("reschedule", "hi"),
        ("status", "en"),
        ("status", "te"),
        ("status", "hi"),
    ],
)
def test_booking_action_replies_exist(action: str, language: str) -> None:
    reply = booking_action_reply(action, language)

    assert isinstance(reply, str)
    assert reply.strip()


@pytest.mark.parametrize(
    "action",
    ["cancel", "reschedule", "status"],
)
def test_mixed_language_uses_english_reply(action: str) -> None:
    assert booking_action_reply(action, "mixed") == (BOOKING_ACTION_REPLIES[action]["en"])


def test_all_actions_have_replies_in_three_languages() -> None:
    for action in ("cancel", "reschedule", "status"):
        assert set(BOOKING_ACTION_REPLIES[action]) == {"en", "te", "hi"}
