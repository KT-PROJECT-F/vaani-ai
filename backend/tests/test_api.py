from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.agent.schemas import ServiceRequest
from app.agent.state import AgentState


def test_health(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_chat(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run_agent(
        message: str,
        session_id: UUID | None = None,
    ) -> AgentState:
        return {
            "message": message,
            "language": "en",
            "request": ServiceRequest(
                service="electrician",
                problem="Need an electrician",
                urgency="today",
                city="Guntur",
            ),
            "reply": "I can help arrange an electrician in Guntur.",
            "safety_steps": [],
        }

    monkeypatch.setattr("app.api.v1.chat.run_agent", fake_run_agent)

    r = client.post(
        "/api/v1/chat",
        json={"message": "Need an electrician in Guntur now"},
    )

    assert r.status_code == 200
    body = r.json()
    assert body["request"]["service"] == "electrician"
    assert body["request"]["city"] == "Guntur"
    assert body["price_range"] == [200, 600]


def test_chat_rejects_empty_message(client: TestClient) -> None:
    r = client.post("/api/v1/chat", json={"message": ""})
    assert r.status_code == 422


def test_voice_without_stt_returns_503(client: TestClient) -> None:
    r = client.post(
        "/api/v1/voice",
        files={"file": ("a.webm", b"fake-audio", "audio/webm")},
    )
    assert r.status_code == 503
