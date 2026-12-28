import importlib.util
import json
import sys
from pathlib import Path

import pytest

from app.agent.schemas import PhotoDiagnosis

SCRIPT_PATH = Path(__file__).resolve().parents[2] / "evals" / "run_image_evals.py"

spec = importlib.util.spec_from_file_location("run_image_evals", SCRIPT_PATH)
assert spec is not None
assert spec.loader is not None

runner = importlib.util.module_from_spec(spec)
sys.modules["run_image_evals"] = runner
spec.loader.exec_module(runner)


def test_score_predictions_calculates_service_accuracy_and_hazard_recall() -> None:
    labels = [
        {"file": "one.jpg", "service": "electrician", "hazard": True},
        {"file": "two.jpg", "service": "plumber", "hazard": True},
        {"file": "three.jpg", "service": "carpenter", "hazard": False},
        {"file": "four.jpg", "service": "painter", "hazard": False},
    ]
    predictions = [
        PhotoDiagnosis(
            service="electrician",
            problem="Exposed wires",
            hazard=True,
            confidence=0.95,
        ),
        PhotoDiagnosis(
            service="plumber",
            problem="Leaking pipe",
            hazard=False,
            confidence=0.9,
        ),
        PhotoDiagnosis(
            service="carpenter",
            problem="Broken hinge",
            hazard=False,
            confidence=0.9,
        ),
        PhotoDiagnosis(
            service="plumber",
            problem="Water leak",
            hazard=False,
            confidence=0.8,
        ),
    ]

    metrics = runner.score_predictions(labels, predictions)

    assert metrics["total"] == 4
    assert metrics["diagnosed"] == 4
    assert metrics["service_accuracy"] == 0.75
    assert metrics["hazard_positive"] == 2
    assert metrics["hazard_detected"] == 1
    assert metrics["hazard_recall"] == 0.5


def test_score_predictions_counts_failed_diagnosis_as_incorrect() -> None:
    labels = [
        {"file": "one.jpg", "service": "plumber", "hazard": True},
        {"file": "two.jpg", "service": "electrician", "hazard": False},
    ]

    metrics = runner.score_predictions(labels, [None, None])

    assert metrics["service_accuracy"] == 0
    assert metrics["diagnosed"] == 0
    assert metrics["hazard_recall"] == 0


def test_score_predictions_returns_none_when_no_hazard_examples() -> None:
    labels = [{"file": "one.jpg", "service": "plumber", "hazard": False}]
    predictions = [
        PhotoDiagnosis(
            service="plumber",
            problem="Leaking tap",
            hazard=False,
            confidence=0.9,
        )
    ]

    metrics = runner.score_predictions(labels, predictions)

    assert metrics["hazard_positive"] == 0
    assert metrics["hazard_recall"] is None


def test_score_predictions_rejects_mismatched_lengths() -> None:
    labels = [{"file": "one.jpg", "service": "plumber", "hazard": False}]

    with pytest.raises(ValueError, match="equal lengths"):
        runner.score_predictions(labels, [])


def test_load_labels_reads_jsonl(tmp_path: Path) -> None:
    labels_path = tmp_path / "labels.jsonl"
    labels_path.write_text(
        json.dumps({"file": "tap.jpg", "service": "plumber", "hazard": False}) + "\n",
        encoding="utf-8",
    )

    labels = runner.load_labels(labels_path)

    assert labels == [{"file": "tap.jpg", "service": "plumber", "hazard": False}]


def test_load_labels_rejects_invalid_json(tmp_path: Path) -> None:
    labels_path = tmp_path / "labels.jsonl"
    labels_path.write_text("{invalid json}\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Invalid JSON"):
        runner.load_labels(labels_path)


def test_load_labels_rejects_invalid_fields(tmp_path: Path) -> None:
    labels_path = tmp_path / "labels.jsonl"
    labels_path.write_text(
        json.dumps({"file": "tap.jpg", "service": "plumber"}) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Invalid label fields"):
        runner.load_labels(labels_path)


def test_run_evaluation_honors_limit_and_uses_fake_diagnosis(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    images_dir = tmp_path / "images"
    images_dir.mkdir()

    labels_path = tmp_path / "labels.jsonl"
    labels = [
        {"file": "one.jpg", "service": "plumber", "hazard": False},
        {"file": "two.jpg", "service": "electrician", "hazard": True},
    ]

    for label in labels:
        (images_dir / label["file"]).write_bytes(b"fake-image")

    labels_path.write_text(
        "".join(json.dumps(label) + "\n" for label in labels),
        encoding="utf-8",
    )

    calls: list[bytes] = []

    def fake_diagnose(
        image: bytes,
        mime_type: str,
        *,
        note: str = "",
    ) -> PhotoDiagnosis:
        calls.append(image)
        assert mime_type == "image/jpeg"
        return PhotoDiagnosis(
            service="plumber",
            problem="Leaking tap",
            hazard=False,
            confidence=0.9,
        )

    metrics = runner.run_evaluation(
        labels_path=labels_path,
        images_dir=images_dir,
        limit=1,
        diagnose_fn=fake_diagnose,
    )

    assert len(calls) == 1
    assert metrics["total"] == 1
    assert metrics["service_accuracy"] == 1
    assert "Not diagnosed (counted as wrong): 0" in capsys.readouterr().out


def test_main_returns_failure_when_no_photo_is_diagnosed(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(sys, "argv", ["run_image_evals.py"])
    monkeypatch.setattr(runner, "run_evaluation", lambda **kwargs: {"diagnosed": 0})

    exit_code = runner.main()

    assert exit_code == 1
    assert "No photo was diagnosed. Check GOOGLE_API_KEY" in capsys.readouterr().out


def test_run_evaluation_reports_undetected_photos_as_wrong(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    images_dir = tmp_path / "images"
    images_dir.mkdir()
    labels = [
        {"file": "diagnosed.jpg", "service": "plumber", "hazard": False},
        {"file": "not_diagnosed.jpg", "service": "electrician", "hazard": True},
    ]
    for label in labels:
        (images_dir / label["file"]).write_bytes(label["file"].encode())

    labels_path = tmp_path / "labels.jsonl"
    labels_path.write_text(
        "".join(json.dumps(label) + "\n" for label in labels),
        encoding="utf-8",
    )

    def fake_diagnose(
        image: bytes,
        mime_type: str,
        *,
        note: str = "",
    ) -> PhotoDiagnosis | None:
        if image == b"not_diagnosed.jpg":
            return None
        return PhotoDiagnosis(
            service="plumber",
            problem="Leaking tap",
            hazard=False,
            confidence=0.9,
        )

    metrics = runner.run_evaluation(
        labels_path=labels_path,
        images_dir=images_dir,
        diagnose_fn=fake_diagnose,
    )

    assert metrics["total"] == 2
    assert metrics["diagnosed"] == 1
    assert "Not diagnosed (counted as wrong): 1" in capsys.readouterr().out


def test_run_evaluation_stops_on_rate_limit(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    images_dir = tmp_path / "images"
    images_dir.mkdir()

    labels_path = tmp_path / "labels.jsonl"
    labels = [
        {"file": "one.jpg", "service": "plumber", "hazard": False},
        {"file": "two.jpg", "service": "electrician", "hazard": True},
    ]

    for label in labels:
        (images_dir / label["file"]).write_bytes(b"fake-image")

    labels_path.write_text(
        "".join(json.dumps(label) + "\n" for label in labels),
        encoding="utf-8",
    )

    calls = 0

    class RateLimitError(RuntimeError):
        status_code = 429

    def fake_diagnose(
        image: bytes,
        mime_type: str,
        *,
        note: str = "",
    ) -> PhotoDiagnosis:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RateLimitError("Gemini rate limit exceeded")
        return PhotoDiagnosis(
            service="plumber",
            problem="Leaking tap",
            hazard=False,
            confidence=0.9,
        )

    timestamps = iter([0.0, 2.0, 10.0, 15.0])
    monkeypatch.setattr(runner.time, "perf_counter", lambda: next(timestamps))

    metrics = runner.run_evaluation(
        labels_path=labels_path,
        images_dir=images_dir,
        diagnose_fn=fake_diagnose,
    )

    output = capsys.readouterr().out

    assert calls == 2
    assert metrics["total"] == 1
    assert metrics["average_seconds"] == 2.0
    assert metrics["rate_limited"] is True
    assert "Rate limit reached" in output
    assert "Image evaluation summary" in output


def test_run_evaluation_returns_none_average_when_first_call_is_rate_limited(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    images_dir = tmp_path / "images"
    images_dir.mkdir()

    labels_path = tmp_path / "labels.jsonl"
    label = {"file": "one.jpg", "service": "plumber", "hazard": False}
    (images_dir / label["file"]).write_bytes(b"fake-image")
    labels_path.write_text(json.dumps(label) + "\n", encoding="utf-8")

    class RateLimitError(RuntimeError):
        status_code = 429

    def fake_diagnose(
        image: bytes,
        mime_type: str,
        *,
        note: str = "",
    ) -> PhotoDiagnosis:
        raise RateLimitError("Gemini rate limit exceeded")

    timestamps = iter([0.0, 3.0])
    monkeypatch.setattr(runner.time, "perf_counter", lambda: next(timestamps))

    metrics = runner.run_evaluation(
        labels_path=labels_path,
        images_dir=images_dir,
        diagnose_fn=fake_diagnose,
    )

    output = capsys.readouterr().out

    assert metrics["total"] == 0
    assert metrics["diagnosed"] == 0
    assert metrics["average_seconds"] is None
    assert metrics["rate_limited"] is True
    assert "No images were evaluated." in output


def test_run_evaluation_rejects_missing_image(tmp_path: Path) -> None:
    labels_path = tmp_path / "labels.jsonl"
    labels_path.write_text(
        json.dumps({"file": "missing.jpg", "service": "plumber", "hazard": False}) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(FileNotFoundError, match="missing.jpg"):
        runner.run_evaluation(
            labels_path=labels_path,
            images_dir=tmp_path / "images",
            diagnose_fn=lambda *args, **kwargs: None,
        )


def test_run_evaluation_rejects_zero_limit(tmp_path: Path) -> None:
    labels_path = tmp_path / "labels.jsonl"
    labels_path.write_text(
        json.dumps({"file": "one.jpg", "service": "plumber", "hazard": False}) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="at least 1"):
        runner.run_evaluation(
            labels_path=labels_path,
            images_dir=tmp_path,
            limit=0,
        )


def test_rate_limit_detection_handles_nested_exception_group() -> None:
    class RateLimitError(RuntimeError):
        status_code = 429

    error = ExceptionGroup(
        "provider failures",
        [RuntimeError("unavailable"), RateLimitError("quota exceeded")],
    )

    assert runner.is_rate_limit_error(error) is True


def test_load_labels_rejects_unsupported_service(tmp_path: Path) -> None:
    labels_path = tmp_path / "labels.jsonl"
    labels_path.write_text(
        json.dumps({"file": "tap.jpg", "service": "electrian", "hazard": False}) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Invalid label fields"):
        runner.load_labels(labels_path)


def test_load_labels_rejects_non_string_note(tmp_path: Path) -> None:
    labels_path = tmp_path / "labels.jsonl"
    labels_path.write_text(
        json.dumps(
            {
                "file": "tap.jpg",
                "service": "plumber",
                "hazard": False,
                "note": 123,
            }
        )
        + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Invalid label fields"):
        runner.load_labels(labels_path)
