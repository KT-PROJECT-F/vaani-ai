import logging
from io import StringIO
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.agent.schemas import ServiceRequest
from app.agent.state import AgentState
from app.api.v1 import chat
from app.core.logging import RequestIdFilter, request_id_context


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


def test_request_id_is_generated(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    request_id = UUID(response.headers["X-Request-ID"])
    assert request_id.version == 4


def test_valid_request_id_is_echoed(client: TestClient) -> None:
    request_id = "frontend-request-123"

    response = client.get("/health", headers={"X-Request-ID": request_id})

    assert response.headers["X-Request-ID"] == request_id


@pytest.mark.parametrize("request_id", ["invalid/request", "a" * 65])
def test_invalid_request_id_is_replaced(
    client: TestClient,
    request_id: str,
) -> None:
    response = client.get("/health", headers={"X-Request-ID": request_id})

    generated_id = UUID(response.headers["X-Request-ID"])
    assert generated_id.version == 4
    assert str(generated_id) != request_id


def test_not_found_response_has_request_id(client: TestClient) -> None:
    response = client.get("/not-found")

    assert response.status_code == 404
    assert response.headers["X-Request-ID"]


def test_rate_limited_response_has_request_id(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(chat, "run_agent", mock_run_agent)

    limit = int(chat.settings.chat_rate_limit.split("/", maxsplit=1)[0])
    for _ in range(limit):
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
    assert UUID(response.headers["X-Request-ID"]).version == 4


def test_request_id_is_in_access_log(
    client: TestClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    request_id = "log-request-123"
    caplog.handler.addFilter(RequestIdFilter())
    caplog.set_level(logging.INFO, logger="app.api.middleware")

    response = client.get("/health", headers={"X-Request-ID": request_id})

    assert response.status_code == 200
    request_logs = [
        record
        for record in caplog.records
        if record.name == "app.api.middleware" and record.getMessage().startswith("request ")
    ]
    assert len(request_logs) == 1
    assert request_logs[0].__dict__["request_id"] == request_id
    assert "method=GET" in request_logs[0].getMessage()
    assert "path=/health" in request_logs[0].getMessage()
    assert "status=200" in request_logs[0].getMessage()
    assert "duration_ms=" in request_logs[0].getMessage()


def test_request_id_is_in_agent_log(
    client: TestClient,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    request_id = "agent-log-request-123"
    caplog.handler.addFilter(RequestIdFilter())
    caplog.set_level(logging.INFO, logger="request-id-test.agent")

    def log_from_run_agent(
        message: str,
        session_id: UUID | None = None,
    ) -> AgentState:
        logging.getLogger("request-id-test.agent").info("inside run_agent")
        return mock_run_agent(message)

    monkeypatch.setattr(chat, "run_agent", log_from_run_agent)
    response = client.post(
        "/api/v1/chat",
        json={"message": "Need an electrician in Guntur"},
        headers={"X-Request-ID": request_id},
    )

    assert response.status_code == 200
    agent_log = next(
        record
        for record in caplog.records
        if record.name == "request-id-test.agent" and record.getMessage() == "inside run_agent"
    )
    assert agent_log.__dict__["request_id"] == request_id


def test_logs_outside_a_request_use_dash(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.handler.addFilter(RequestIdFilter())
    caplog.set_level(logging.INFO)
    logging.getLogger("request-id-test").info("outside request")

    record = next(record for record in caplog.records if record.getMessage() == "outside request")
    assert record.__dict__["request_id"] == "-"


def test_handler_added_after_setup_can_format_request_id() -> None:
    stream = StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(request_id)s %(message)s"))
    logger = logging.getLogger("request-id-test.late-handler")
    previous_level = logger.level
    logger.setLevel(logging.INFO)
    root_logger = logging.getLogger()
    root_logger.addHandler(handler)
    token = request_id_context.set("late-handler-request-123")

    try:
        logger.info("late handler")
    finally:
        request_id_context.reset(token)
        root_logger.removeHandler(handler)
        handler.close()
        logger.setLevel(previous_level)

    assert stream.getvalue().strip() == "late-handler-request-123 late handler"


def test_request_id_header_is_exposed_to_cors(client: TestClient) -> None:
    response = client.get(
        "/health",
        headers={"Origin": "http://localhost:5173"},
    )

    assert "X-Request-ID" in response.headers["Access-Control-Expose-Headers"]
