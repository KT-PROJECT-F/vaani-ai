"""Tests for multi-turn conversation evaluation utilities."""

import json
import sys
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

EVALS_PATH = Path(__file__).resolve().parents[2] / "evals"
sys.path.insert(0, str(EVALS_PATH))

from run_conversation_evals import (  # noqa: E402
    accuracy,
    load_cases,
    main,
    run_conversations,
    score_results,
)


def make_case() -> dict[str, Any]:
    """Return a valid conversation with two turns."""
    return {
        "id": "en-01",
        "language": "en",
        "turns": [
            {
                "message": "I need a plumber",
                "expected": {
                    "service": "plumber",
                    "city": None,
                    "time_window": None,
                    "language": "en",
                },
            },
            {
                "message": "In Hyderabad",
                "expected": {
                    "service": "plumber",
                    "city": "Hyderabad",
                    "time_window": None,
                    "language": "en",
                },
            },
        ],
    }


def write_dataset(
    tmp_path: Path,
    cases: list[dict[str, Any]],
) -> Path:
    """Write conversation cases to a temporary JSONL dataset."""
    dataset = tmp_path / "conversations.jsonl"
    dataset.write_text(
        "".join(json.dumps(case) + "\n" for case in cases),
        encoding="utf-8",
    )
    return dataset


def test_load_cases_reads_valid_conversations(tmp_path: Path) -> None:
    dataset = write_dataset(tmp_path, [make_case()])

    cases = load_cases(dataset)

    assert len(cases) == 1
    assert cases[0]["id"] == "en-01"
    assert len(cases[0]["turns"]) == 2


def test_load_cases_rejects_invalid_json(tmp_path: Path) -> None:
    dataset = tmp_path / "conversations.jsonl"
    dataset.write_text("{invalid json}\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Invalid JSON on line 1"):
        load_cases(dataset)


@pytest.mark.parametrize("turn_count", [0, 1, 5])
def test_load_cases_rejects_invalid_turn_count(
    tmp_path: Path,
    turn_count: int,
) -> None:
    case = make_case()
    case["turns"] = [case["turns"][0]] * turn_count
    dataset = write_dataset(tmp_path, [case])

    with pytest.raises(ValueError, match="each conversation needs 2–4 turns"):
        load_cases(dataset)


def test_load_cases_rejects_missing_expected_fields(
    tmp_path: Path,
) -> None:
    case = make_case()
    del case["turns"][0]["expected"]["service"]

    dataset = write_dataset(tmp_path, [case])

    with pytest.raises(ValueError, match="missing expected fields"):
        load_cases(dataset)


@pytest.mark.parametrize(
    ("field", "value", "error"),
    [
        ("service", "invalid_service", "invalid expected service"),
        ("language", "fr", "invalid expected language"),
        ("city", 123, "expected city must be a string or null"),
        ("time_window", 123, "expected time_window must be a string or null"),
    ],
)
def test_load_cases_rejects_invalid_expected_values(
    tmp_path: Path,
    field: str,
    value: Any,
    error: str,
) -> None:
    case = make_case()
    case["turns"][0]["expected"][field] = value
    dataset = write_dataset(tmp_path, [case])

    with pytest.raises(ValueError, match=error):
        load_cases(dataset)


def test_load_cases_rejects_duplicate_ids(tmp_path: Path) -> None:
    case = make_case()
    dataset = write_dataset(tmp_path, [case, case])

    with pytest.raises(ValueError, match="duplicate id"):
        load_cases(dataset)


def test_score_results_calculates_field_and_language_accuracy() -> None:
    results = [
        {
            "conversation_id": "en-01",
            "conversation_language": "en",
            "turn_number": 1,
            "message": "I need a plumber",
            "expected": {
                "service": "plumber",
                "city": None,
                "time_window": None,
                "language": "en",
            },
            "actual": {
                "service": "plumber",
                "city": None,
                "time_window": None,
                "language": "en",
            },
        },
        {
            "conversation_id": "en-01",
            "conversation_language": "en",
            "turn_number": 2,
            "message": "In Hyderabad",
            "expected": {
                "service": "plumber",
                "city": "Hyderabad",
                "time_window": None,
                "language": "en",
            },
            "actual": {
                "service": "plumber",
                "city": "Vijayawada",
                "time_window": None,
                "language": "en",
            },
        },
    ]

    report = score_results(results)

    assert report["total_turns"] == 2
    assert report["correct"]["service"] == 2
    assert report["correct"]["city"] == 1
    assert report["correct"]["time_window"] == 2
    assert report["correct"]["language"] == 2

    assert report["language_totals"]["en"]["city"] == 2
    assert report["language_correct"]["en"]["city"] == 1

    assert len(report["failures"]) == 1
    assert report["failures"][0]["conversation_id"] == "en-01"
    assert report["failures"][0]["turn_number"] == 2
    assert report["failures"][0]["mismatches"]["city"] == {
        "expected": "Hyderabad",
        "actual": "Vijayawada",
    }


def test_accuracy_handles_zero_total() -> None:
    assert accuracy(0, 0) == "N/A"


def test_accuracy_formats_percentage() -> None:
    assert accuracy(9, 10) == "90.0%"


def test_default_evaluation_does_not_call_llm() -> None:
    cases = [make_case()]

    with (
        patch(
            "run_conversation_evals.make_structured_extractor",
            side_effect=AssertionError("LLM extractor must not be created"),
        ) as extractor,
        patch(
            "app.agent.nodes.language.llm_detect_language",
            side_effect=AssertionError("LLM language detection must not run"),
        ) as language_detector,
    ):
        results = run_conversations(cases)

    assert len(results) == 2
    extractor.assert_not_called()
    language_detector.assert_not_called()


def test_main_exits_nonzero_when_failures_exist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "argv", ["run_conversation_evals"])

    with (
        patch("run_conversation_evals.load_cases", return_value=[make_case()]),
        patch("run_conversation_evals.run_conversations", return_value=[]),
        patch(
            "run_conversation_evals.score_results",
            return_value={"failures": [{}]},
        ),
        patch("run_conversation_evals.print_report"),
        pytest.raises(SystemExit) as exc_info,
    ):
        main()

    assert exc_info.value.code == 1
