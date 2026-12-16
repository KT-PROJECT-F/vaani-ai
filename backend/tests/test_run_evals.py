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

GROQ_DAILY_LIMIT_MESSAGE = (
    "Rate limit reached for model `openai/gpt-oss-20b` "
    "in organization `org_test` service tier `on_demand` "
    "on tokens per day (TPD): Limit 200000, "
    "Used 198837, Requested 1852."
)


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
                "intent": "service_request",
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

    outcome = run_evals.extract_with_retries(
        fake_extract,
        "test request",
        "test-001",
        sleep=waits.append,
    )

    assert outcome.result.service == "plumber"
    assert outcome.retries == 1
    assert outcome.failed is False
    assert outcome.daily_limit is False
    assert calls == 2
    assert waits == [1]


def test_falls_back_after_maximum_retries() -> None:
    calls = 0
    waits = []

    def fake_extract(text: str) -> SimpleNamespace:
        nonlocal calls
        calls += 1
        raise RuntimeError("429 rate limit exceeded")

    outcome = run_evals.extract_with_retries(
        fake_extract,
        "test request",
        "test-002",
        sleep=waits.append,
    )

    assert outcome.result is None
    assert outcome.retries == run_evals.MAX_RETRIES
    assert outcome.failed is True
    assert outcome.daily_limit is False
    assert calls == run_evals.MAX_RETRIES + 1
    assert waits == [1, 2, 4]


def test_does_not_retry_daily_token_limit() -> None:
    class DailyLimitError(RuntimeError):
        status_code = 429

    calls = 0
    waits = []

    def fake_extract(text: str) -> SimpleNamespace:
        nonlocal calls
        calls += 1

        groq_error = DailyLimitError(GROQ_DAILY_LIMIT_MESSAGE)
        gemini_error = RuntimeError("Gemini provider unavailable")

        raise ExceptionGroup(
            "All LLM providers failed",
            [groq_error, gemini_error],
        )

    outcome = run_evals.extract_with_retries(
        fake_extract,
        "test request",
        "test-daily-limit",
        sleep=waits.append,
    )

    assert outcome.result is None
    assert outcome.retries == 0
    assert outcome.failed is True
    assert outcome.daily_limit is True
    assert calls == 1
    assert waits == []


def test_does_not_retry_non_rate_limit_error() -> None:
    calls = 0
    waits = []

    def fake_extract(text: str) -> SimpleNamespace:
        nonlocal calls
        calls += 1
        raise ValueError("Invalid extraction response")

    outcome = run_evals.extract_with_retries(
        fake_extract,
        "test request",
        "test-003",
        sleep=waits.append,
    )

    assert outcome.result is None
    assert outcome.retries == 0
    assert outcome.failed is True
    assert outcome.daily_limit is False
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


def test_main_skips_llm_after_daily_limit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    write_dataset(tmp_path, monkeypatch, count=3)

    class DailyLimitError(RuntimeError):
        status_code = 429

    llm_calls = 0
    fallback_calls = 0

    def fake_extract(text: str) -> SimpleNamespace:
        nonlocal llm_calls
        llm_calls += 1

        groq_error = DailyLimitError(GROQ_DAILY_LIMIT_MESSAGE)
        gemini_error = RuntimeError("Gemini provider unavailable")

        raise ExceptionGroup(
            "All LLM providers failed",
            [groq_error, gemini_error],
        )

    def fake_fallback(text: str) -> SimpleNamespace:
        nonlocal fallback_calls
        fallback_calls += 1
        return make_result()

    monkeypatch.setattr(run_evals, "make_structured_extractor", lambda: fake_extract)
    monkeypatch.setattr(run_evals, "rule_based_extract", fake_fallback)
    monkeypatch.setattr(run_evals.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_evals.py",
            "--delay",
            "1",
            "--max-fallback-ratio",
            "1",
        ],
    )

    assert run_evals.main() == 0

    output = capsys.readouterr().out

    assert llm_calls == 1
    assert fallback_calls == 3
    assert "Groq daily limit hit:    yes" in output


def test_rule_based_mode_ignores_fallback_threshold_and_does_not_delay(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_dataset(tmp_path, monkeypatch, count=2)

    waits = []

    monkeypatch.setattr(run_evals, "make_structured_extractor", lambda: None)
    monkeypatch.setattr(run_evals, "rule_based_extract", lambda text: make_result())
    monkeypatch.setattr(run_evals.time, "sleep", waits.append)
    monkeypatch.setattr(
        sys,
        "argv",
        ["run_evals.py", "--delay", "1", "--max-fallback-ratio", "0"],
    )

    assert run_evals.main() == 0
    assert waits == []


def test_does_not_treat_unrelated_429_reference_as_rate_limit() -> None:
    error = RuntimeError("Customer ID 429 not found")
    assert run_evals.is_rate_limit_error(error) is False


def test_main_writes_json_report_with_language_field_counts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cases = [
        {
            "id": "en-001",
            "text": "English request",
            "language": "en",
            "expected": {
                "service": "plumber",
                "urgency": "today",
                "city": "Hyderabad",
                "area": "Madhapur",
                "intent": "service_request",
            },
        },
        {
            "id": "en-002",
            "text": "Another English request",
            "language": "en",
            "expected": {
                "service": "electrician",
                "urgency": "emergency",
                "city": "Hyderabad",
                "intent": "service_request",
            },
        },
        {
            "id": "hi-001",
            "text": "Hindi request",
            "language": "hi",
            "expected": {
                "service": "plumber",
                "urgency": "today",
                "city": "Vijayawada",
                "intent": "service_request",
            },
        },
    ]

    dataset = tmp_path / "dataset.jsonl"
    dataset.write_text(
        "\n".join(json.dumps(case) for case in cases),
        encoding="utf-8",
    )
    output = tmp_path / "results.json"

    monkeypatch.setattr(run_evals, "DATASET", dataset)
    monkeypatch.setattr(run_evals, "make_structured_extractor", lambda: None)

    def fake_extract(text: str) -> SimpleNamespace:
        if text == "English request":
            return make_result(area="Madhapur")
        if text == "Another English request":
            return make_result(service="plumber", urgency="today")
        return make_result(city="Hyderabad")

    monkeypatch.setattr(run_evals, "rule_based_extract", fake_extract)
    monkeypatch.setattr(sys, "argv", ["run_evals.py", "--json", str(output)])

    assert run_evals.main() == 0

    report = json.loads(output.read_text(encoding="utf-8"))

    assert report["mode"] == "rule-based"
    assert report["case_count"] == 3
    assert report["overall_accuracy"] == pytest.approx(0.7)

    assert report["extraction"]["languages"]["en"]["service"] == {
        "correct": 1,
        "total": 2,
    }
    assert report["extraction"]["languages"]["en"]["city"] == {
        "correct": 2,
        "total": 2,
    }
    assert report["extraction"]["languages"]["en"]["area"] == {
        "correct": 1,
        "total": 1,
    }
    assert report["extraction"]["languages"]["en"]["time_window"] == {
        "correct": 0,
        "total": 0,
    }
    assert report["extraction"]["languages"]["hi"]["city"] == {
        "correct": 0,
        "total": 1,
    }
    assert report["extraction"]["languages"]["hi"]["time_window"] == {
        "correct": 0,
        "total": 0,
    }

    # Intent and extraction are reported separately.
    assert report["intent"]["correct"] == 3
    assert report["intent"]["total"] == 3
    assert report["intent"]["accuracy"] == pytest.approx(1.0)
    assert report["extraction"]["service_request_cases"] == 3
    assert report["extraction"]["overall_accuracy"] == pytest.approx(0.7)


def test_main_does_not_write_json_without_json_option(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_dataset(tmp_path, monkeypatch, count=2)

    monkeypatch.setattr(run_evals, "make_structured_extractor", lambda: None)
    monkeypatch.setattr(run_evals, "rule_based_extract", lambda text: make_result())
    monkeypatch.setattr(sys, "argv", ["run_evals.py", "--delay", "0"])

    assert run_evals.main() == 0
    assert list(tmp_path.glob("*.json")) == []


def test_does_not_detect_daily_limit_without_rate_limit() -> None:
    error = RuntimeError("tokens per day information unavailable")

    assert run_evals.is_daily_limit_error(error) is False


def write_custom_dataset(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    cases: list[dict],
) -> None:
    dataset = tmp_path / "custom_dataset.jsonl"
    dataset.write_text(
        "\n".join(json.dumps(case) for case in cases),
        encoding="utf-8",
    )
    monkeypatch.setattr(run_evals, "DATASET", dataset)


def test_intent_scoring_skips_non_service_extraction_and_writes_json(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    cases = [
        {
            "id": "en-001",
            "text": "Hello",
            "language": "en",
            "expected": {"intent": "greeting"},
        },
        {
            "id": "hi-001",
            "text": "Thank you",
            "language": "hi",
            "expected": {"intent": "thanks"},
        },
        {
            "id": "te-001",
            "text": "Need a plumber",
            "language": "te",
            "expected": {
                "intent": "service_request",
                "service": "plumber",
            },
        },
        {
            "id": "mixed-001",
            "text": "Weather question",
            "language": "mixed",
            "expected": {"intent": "other"},
        },
    ]

    write_custom_dataset(tmp_path, monkeypatch, cases)

    predictions = {
        "Hello": "greeting",
        "Thank you": "greeting",
        "Need a plumber": "service_request",
        "Weather question": "other",
    }

    monkeypatch.setattr(
        run_evals,
        "classify_intent",
        lambda text: predictions[text],
    )

    extraction_calls = []

    def fake_extract(text: str) -> SimpleNamespace:
        extraction_calls.append(text)
        return make_result(service="plumber")

    monkeypatch.setattr(run_evals, "make_structured_extractor", lambda: None)
    monkeypatch.setattr(run_evals, "rule_based_extract", fake_extract)

    output = tmp_path / "intent-report.json"
    monkeypatch.setattr(
        sys,
        "argv",
        ["run_evals.py", "--delay", "0", "--json", str(output)],
    )

    assert run_evals.main() == 0

    captured = capsys.readouterr().out

    # Only the service-request case should be extracted.
    assert extraction_calls == ["Need a plumber"]

    # Three of four intent predictions are correct.
    assert "Intent accuracy: 3/4 (75.0%)" in captured

    # Check the misclassification format.
    assert "hi-001: thanks -> greeting" in captured

    report = json.loads(output.read_text(encoding="utf-8"))

    # Intent and extraction data must be separate.
    assert report["intent"]["correct"] == 3
    assert report["intent"]["total"] == 4
    assert report["intent"]["accuracy"] == pytest.approx(0.75)

    assert report["intent"]["by_language"]["en"] == {
        "correct": 1,
        "total": 1,
    }
    assert report["intent"]["by_language"]["hi"] == {
        "correct": 0,
        "total": 1,
    }
    assert report["intent"]["by_language"]["te"] == {
        "correct": 1,
        "total": 1,
    }
    assert report["intent"]["by_language"]["mixed"] == {
        "correct": 1,
        "total": 1,
    }

    assert report["intent"]["misclassifications"] == ["hi-001: thanks -> greeting"]

    assert report["extraction"]["service_request_cases"] == 1
    assert report["extraction"]["fields"]["service"] == {
        "correct": 1,
        "total": 1,
    }


def test_does_not_initialize_extractor_without_service_cases(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cases = [
        {
            "id": "en-001",
            "text": "Hello",
            "language": "en",
            "expected": {"intent": "greeting"},
        },
        {
            "id": "hi-001",
            "text": "Thank you",
            "language": "hi",
            "expected": {"intent": "thanks"},
        },
    ]

    write_custom_dataset(tmp_path, monkeypatch, cases)

    monkeypatch.setattr(
        run_evals,
        "classify_intent",
        lambda text: "greeting" if text == "Hello" else "thanks",
    )

    def unexpected_extractor() -> None:
        pytest.fail("Extractor should not be initialized without service cases")

    def unexpected_extraction(text: str) -> SimpleNamespace:
        pytest.fail(f"Unexpected extraction call for: {text}")

    monkeypatch.setattr(
        run_evals,
        "make_structured_extractor",
        unexpected_extractor,
    )
    monkeypatch.setattr(
        run_evals,
        "rule_based_extract",
        unexpected_extraction,
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["run_evals.py", "--delay", "0"],
    )

    assert run_evals.main() == 0


def test_load_cases_rejects_missing_expected_intent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cases = [
        {
            "id": "en-099",
            "text": "Hello",
            "language": "en",
            "expected": {},
        }
    ]

    write_custom_dataset(tmp_path, monkeypatch, cases)

    with pytest.raises(ValueError, match="en-099: missing expected.intent"):
        run_evals.load_cases()


def test_load_cases_rejects_invalid_expected_intent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cases = [
        {
            "id": "hi-099",
            "text": "Hello",
            "language": "hi",
            "expected": {"intent": "unknown_intent"},
        }
    ]

    write_custom_dataset(tmp_path, monkeypatch, cases)

    with pytest.raises(ValueError, match="hi-099: invalid expected.intent"):
        run_evals.load_cases()
