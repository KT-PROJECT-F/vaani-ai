"""Evaluate rule-based and LLM language detection against the multilingual dataset."""

import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.agent.nodes.language import detect_language, llm_detect_language  # noqa: E402

DATASET_PATH = Path(__file__).with_name("language_dataset.jsonl")


def load_dataset() -> list[dict[str, Any]]:
    with DATASET_PATH.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def evaluate(
    cases: list[dict[str, Any]],
    detector: Any,
    delay: float = 0.0,
) -> tuple[int, dict[str, list[bool]], list[dict[str, Any]]]:
    correct = 0
    results: dict[str, list[bool]] = defaultdict(list)
    failures = []

    for index, case in enumerate(cases):
        expected = case["language"]
        predicted = detector(case["text"])
        matched = predicted == expected

        results[expected].append(matched)
        correct += matched

        if not matched:
            failures.append({
                "id": case["id"],
                "expected": expected,
                "predicted": predicted,
            })

        if delay and index < len(cases) - 1:
            time.sleep(delay)

    return correct, results, failures


def print_report(
    name: str,
    total: int,
    correct: int,
    results: dict[str, list[bool]],
    failures: list[dict[str, Any]],
) -> None:
    print(f"\n{name}")
    print("-" * 55)
    print(f"Overall: {correct}/{total} ({correct / total * 100:.1f}%)")
    print("\nAccuracy by language:")

    for language in ("en", "te", "hi", "mixed"):
        values = results.get(language, [])
        if values:
            matches = sum(values)
            print(
                f"  {language:6}: {matches}/{len(values)} "
                f"({matches / len(values) * 100:.1f}%)"
            )

    print(f"\nIncorrect predictions: {len(failures)}")
    for failure in failures:
        print(
            f"  {failure['id']}: expected={failure['expected']}, "
            f"predicted={failure['predicted']}"
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="Seconds between LLM requests (default: 1.0)",
    )
    parser.add_argument(
        "--skip-llm",
        action="store_true",
        help="Evaluate only the rule-based detector",
    )
    args = parser.parse_args()

    if args.delay < 0:
        parser.error("--delay must be non-negative")

    cases = load_dataset()
    if not cases:
        raise SystemExit("Dataset is empty")

    print(f"Loaded {len(cases)} evaluation cases")

    correct, results, failures = evaluate(cases, detect_language)
    print_report("RULE-BASED DETECTOR", len(cases), correct, results, failures)

    if not args.skip_llm:
        print("\nRunning LLM evaluation. This makes real provider requests.")
        correct, results, failures = evaluate(
            cases,
            llm_detect_language,
            delay=args.delay,
        )
        print_report("LLM DETECTOR", len(cases), correct, results, failures)


if __name__ == "__main__":
    main()
