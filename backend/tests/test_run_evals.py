"""Unit tests for the extraction evaluation runner."""

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

RUNNER_PATH = Path(__file__).resolve().parents[2] / "evals" / "run_evals.py"
SPEC = importlib.util.spec_from_file_location("run_evals", RUNNER_PATH)
run_evals = importlib.util.module_from_spec(SPEC)
sys.modules["run_evals"] = run_evals
SPEC.loader.exec_module(run_evals)


def make_result(**overrides: object) -> SimpleNamespace:
    values = {
        "service": "plumber",
        "urgency": "today",
        "city": "Hyderabad",
        "area": "Madhapur",
        "time_window": "morning",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def write_dataset(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    count: int = 1,
) -> None:
    cases = [
        {
            "id": f"test-{i}",
            "text": f"Test request {i}",
            "language": "en",
            "expected": {
                "service": "plumber",
                "urgency": "today",
                "city": "Hyderabad",
                "area": "Madhapur",
                "time_window": "morning",
            },
        }
        for i in range(count)
    ]
    dataset = tmp_path / "dataset.jsonl"
    dataset.write_text(
        "\n".join(json.dumps(case) for case in cases),
        encoding="utf-8",
    )
    monkeypatch.setattr(run_evals, "DATASET", dataset)


def test_retries_rate_limit_then_succeeds() -> None:
    calls = 0
    waits = []

    def fake_extract(text: str) -> SimpleNamespace:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("429 rate limit exceeded")
        return make_result()

    result, retries, failed = run_evals.extract_with_retries(
        fake_extract,
        "test request",
        "test-001",
        sleep=waits.append,
    )

    assert result.service == "plumber"
    assert retries == 1
    assert failed is False
    assert calls == 2
    assert waits == [1]


def test_falls_back_after_maximum_retries() -> None:
    calls = 0
    waits = []

    def fake_extract(text: str) -> SimpleNamespace:
        nonlocal calls
        calls += 1
        raise RuntimeError("429 rate limit exceeded")

    result, retries, failed = run_evals.extract_with_retries(
        fake_extract,
        "test request",
        "test-002",
        sleep=waits.append,
    )

    assert result is None
    assert retries == run_evals.MAX_RETRIES
    assert failed is True
    assert calls == run_evals.MAX_RETRIES + 1
    assert waits == [1, 2, 4]


def test_does_not_retry_non_rate_limit_error() -> None:
    calls = 0
    waits = []

    def fake_extract(text: str) -> SimpleNamespace:
        nonlocal calls
        calls += 1
        raise ValueError("Invalid extraction response")

    result, retries, failed = run_evals.extract_with_retries(
        fake_extract,
        "test request",
        "test-003",
        sleep=waits.append,
    )

    assert result is None
    assert retries == 0
    assert failed is True
    assert calls == 1
    assert waits == []


def test_detects_wrapped_rate_limit_error() -> None:
    try:
        try:
            raise RuntimeError("429 rate limit exceeded")
        except RuntimeError as original:
            raise ValueError("Provider request failed") from original
    except ValueError as wrapped:
        assert run_evals.is_rate_limit_error(wrapped) is True


def test_detects_daily_token_quota_error() -> None:
    error = RuntimeError("Rate limit reached: tokens per day (TPD) limit exceeded")
    assert run_evals.is_daily_quota_error(error) is True


def test_daily_quota_error_stops_evaluation_without_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_dataset(tmp_path, monkeypatch, count=2)

    fallback_calls = []

    def quota_exhausted_extractor(text: str) -> SimpleNamespace:
        raise RuntimeError("Rate limit reached on tokens per day (TPD)")

    def fake_fallback(text: str) -> SimpleNamespace:
        fallback_calls.append(text)
        return make_result()

    monkeypatch.setattr(
        run_evals,
        "make_structured_extractor",
        lambda: quota_exhausted_extractor,
    )
    monkeypatch.setattr(
        run_evals,
        "rule_based_extract",
        fake_fallback,
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["run_evals.py", "--delay", "0"],
    )

    assert run_evals.main() == 2
    assert fallback_calls == []


def test_does_not_detect_unrelated_error() -> None:
    error = RuntimeError("Invalid JSON response")
    assert run_evals.is_rate_limit_error(error) is False


def test_main_fails_when_fallback_ratio_exceeds_limit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_dataset(tmp_path, monkeypatch, count=2)

    def failing_extractor(text: str) -> SimpleNamespace:
        raise ValueError("Extraction failed")

    monkeypatch.setattr(run_evals, "make_structured_extractor", lambda: failing_extractor)
    monkeypatch.setattr(run_evals, "rule_based_extract", lambda text: make_result())
    monkeypatch.setattr(
        sys, "argv", ["run_evals.py", "--delay", "0", "--max-fallback-ratio", "0.2"]
    )

    assert run_evals.main() == 1


def test_rule_based_mode_ignores_fallback_threshold_and_does_not_delay(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_dataset(tmp_path, monkeypatch, count=2)

    waits = []

    monkeypatch.setattr(run_evals, "make_structured_extractor", lambda: None)
    monkeypatch.setattr(run_evals, "rule_based_extract", lambda text: make_result())
    monkeypatch.setattr(run_evals.time, "sleep", waits.append)
    monkeypatch.setattr(sys, "argv", ["run_evals.py", "--delay", "1", "--max-fallback-ratio", "0"])

    assert run_evals.main() == 0
    assert waits == []


def test_does_not_treat_unrelated_429_reference_as_rate_limit() -> None:
    error = RuntimeError("Customer ID 429 not found")
    assert run_evals.is_rate_limit_error(error) is False
