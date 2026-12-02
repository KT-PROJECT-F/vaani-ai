from fastapi.testclient import TestClient

from app.agent.schemas import ServiceRequest
from app.api.ratelimit import limiter
from app.api.v1 import chat
from app.main import app
from app.schemas.api import ChatOut

client = TestClient(app)


async def mock_chat(body):
    return ChatOut(
        reply="Mock response",
        language="en",
        request=ServiceRequest(
            service="electrician",
            city="Guntur",
        ),
        safety_steps=[],
    )


def test_chat_rate_limit(monkeypatch):
    limiter.reset()
    monkeypatch.setattr(chat, "chat", mock_chat)

    for _ in range(20):
        response = client.post(
            "/api/v1/chat",
            json={"message": "Need an electrician in Guntur"},
        )
        assert response.status_code == 200

    response = client.post(
        "/api/v1/chat",
        json={"message": "Need an electrician in Guntur"},
    )

    assert response.status_code == 429
    assert response.json()["detail"] == "Rate limit exceeded"
    assert "Retry-After" in response.headers
