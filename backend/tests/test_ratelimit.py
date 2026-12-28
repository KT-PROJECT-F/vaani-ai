from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.agent.schemas import ServiceRequest
from app.agent.state import AgentState
from app.api.v1 import chat


def mock_run_agent(
    message: str,
    session_id: UUID | None = None,
) -> AgentState:
    return {
        "reply": "Mock response",
        "language": "en",
        "request": ServiceRequest(
            service="electrician",
            city="Guntur",
        ),
        "safety_steps": [],
    }


def test_chat_rate_limit(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(chat, "run_agent", mock_run_agent)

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
