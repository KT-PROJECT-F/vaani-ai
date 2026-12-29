from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.agent.schemas import PhotoDiagnosis
from app.api.v1 import image
from app.core.config import get_settings

URL = "/api/v1/image"
IMAGE_BYTES = b"fake-image-data"


@pytest.fixture
def fake_diagnose(monkeypatch: pytest.MonkeyPatch) -> Mock:
    diagnosis = Mock(
        return_value=PhotoDiagnosis(
            service="plumber",
            problem="Leaking water pipe",
            hazard=False,
            confidence=0.95,
        )
    )
    monkeypatch.setattr(image, "diagnose_photo", diagnosis)
    return diagnosis


@pytest.mark.parametrize(
    "mime_type",
    ["image/jpeg", "image/png", "image/webp"],
)
def test_image_success(
    client: TestClient,
    fake_diagnose: Mock,
    mime_type: str,
) -> None:
    response = client.post(
        URL,
        files={"file": ("photo", IMAGE_BYTES, mime_type)},
        data={"note": "Water leaking from pipe"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "service": "plumber",
        "problem": "Leaking water pipe",
        "hazard": False,
        "confidence": 0.95,
    }

    fake_diagnose.assert_called_once_with(
        IMAGE_BYTES,
        mime_type,
        "Water leaking from pipe",
    )


def test_image_without_note(
    client: TestClient,
    fake_diagnose: Mock,
) -> None:
    response = client.post(
        URL,
        files={"file": ("photo.jpg", IMAGE_BYTES, "image/jpeg")},
    )

    assert response.status_code == 200
    fake_diagnose.assert_called_once_with(
        IMAGE_BYTES,
        "image/jpeg",
        "",
    )


def test_image_empty_file(
    client: TestClient,
    fake_diagnose: Mock,
) -> None:
    response = client.post(
        URL,
        files={"file": ("photo.jpg", b"", "image/jpeg")},
    )

    assert response.status_code == 400
    fake_diagnose.assert_not_called()


def test_image_unsupported_type(
    client: TestClient,
    fake_diagnose: Mock,
) -> None:
    response = client.post(
        URL,
        files={"file": ("photo.gif", IMAGE_BYTES, "image/gif")},
    )

    assert response.status_code == 415
    fake_diagnose.assert_not_called()


def test_image_too_large(
    client: TestClient,
    fake_diagnose: Mock,
) -> None:
    max_bytes = get_settings().max_image_mb * 1024 * 1024
    oversized = b"x" * (max_bytes + 1)

    response = client.post(
        URL,
        files={"file": ("photo.jpg", oversized, "image/jpeg")},
    )

    assert response.status_code == 413
    fake_diagnose.assert_not_called()


def test_image_note_too_long(
    client: TestClient,
    fake_diagnose: Mock,
) -> None:
    response = client.post(
        URL,
        files={"file": ("photo.jpg", IMAGE_BYTES, "image/jpeg")},
        data={"note": "x" * 501},
    )

    assert response.status_code == 422
    fake_diagnose.assert_not_called()


def test_image_note_max_length(
    client: TestClient,
    fake_diagnose: Mock,
) -> None:
    response = client.post(
        URL,
        files={"file": ("photo.jpg", IMAGE_BYTES, "image/jpeg")},
        data={"note": "x" * 500},
    )

    assert response.status_code == 200
    fake_diagnose.assert_called_once()


def test_image_missing_file(
    client: TestClient,
    fake_diagnose: Mock,
) -> None:
    response = client.post(
        URL,
        data={"note": "Leaking pipe"},
    )

    assert response.status_code == 422
    fake_diagnose.assert_not_called()


def test_image_diagnosis_unavailable(
    client: TestClient,
    fake_diagnose: Mock,
) -> None:
    fake_diagnose.return_value = None

    response = client.post(
        URL,
        files={"file": ("photo.jpg", IMAGE_BYTES, "image/jpeg")},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Photo diagnosis unavailable"


def test_image_diagnosis_exception(
    client: TestClient,
    fake_diagnose: Mock,
) -> None:
    fake_diagnose.side_effect = RuntimeError("Gemini unavailable")

    response = client.post(
        URL,
        files={"file": ("photo.jpg", IMAGE_BYTES, "image/jpeg")},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Photo diagnosis unavailable"


def test_image_rate_limit(
    client: TestClient,
    fake_diagnose: Mock,
) -> None:
    for _ in range(5):
        response = client.post(
            URL,
            files={"file": ("photo.jpg", IMAGE_BYTES, "image/jpeg")},
        )
        assert response.status_code == 200

    response = client.post(
        URL,
        files={"file": ("photo.jpg", IMAGE_BYTES, "image/jpeg")},
    )

    assert response.status_code == 429
    assert response.json()["detail"] == "Rate limit exceeded"
    assert fake_diagnose.call_count == 5


def test_image_upload_never_spools_to_disk(
    client: TestClient,
    fake_diagnose: Mock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tempfile import SpooledTemporaryFile

    def prevent_rollover(*args: object, **kwargs: object) -> None:
        pytest.fail("Image upload attempted to spool to disk")

    monkeypatch.setattr(
        SpooledTemporaryFile,
        "rollover",
        prevent_rollover,
    )

    max_bytes = get_settings().max_image_mb * 1024 * 1024

    response = client.post(
        URL,
        files={"file": ("photo.jpg", b"x" * max_bytes, "image/jpeg")},
    )

    assert response.status_code == 200

    response = client.post(
        URL,
        files={"file": ("photo.jpg", b"x" * (max_bytes + 1), "image/jpeg")},
    )

    assert response.status_code == 413
    assert fake_diagnose.call_count == 1
