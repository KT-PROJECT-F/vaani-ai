"""Run the extraction eval suite.

Run from the backend folder:  python ../evals/run_evals.py [--min-accuracy 0.85]

Uses the LLM extractor if keys are set, otherwise the rule-based extractor.
Scores each field separately and exits with code 1 if overall accuracy is below the minimum.
TODO (Pair 2): grow to 100 utterances and save results as EvalRun.
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.agent.nodes.extract import rule_based_extract
from app.agent.schemas import ServiceRequest
from app.llm.router import make_structured_extractor

DATASET = Path(__file__).resolve().parent / "dataset.jsonl"
FIELDS = ["service", "urgency", "city", "area", "time_window"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--min-accuracy", type=float, default=0.0)
    args = parser.parse_args()

    extractor = make_structured_extractor()
    mode = "llm" if extractor else "rule-based"
    extract = extractor or rule_based_extract

    cases = [
        json.loads(line)
        for line in DATASET.read_text(encoding="utf-8").splitlines()
        if line
    ]

    correct: dict[str, int] = defaultdict(int)
    by_language: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    failures: list[str] = []
    fallbacks = 0

    for case in cases:
        try:
            result: ServiceRequest = extract(case["text"])
        except Exception as exc:  # noqa: BLE001 - same fallback as extract_details_node
            print(
                f"WARNING {case['id']}: LLM extraction failed ({exc}); using rule-based"
            )
            result = rule_based_extract(case["text"])
            fallbacks += 1

        for field in FIELDS:
            if field not in case["expected"]:
                continue

            expected = case["expected"][field]
            actual = getattr(result, field)

            if field == "area":
              ok = (actual or "").strip().casefold() == (
                  expected or ""
              ).strip().casefold()
            else:
                ok = actual == expected

            correct[field] += ok
            by_language[case["language"]][0] += ok
            by_language[case["language"]][1] += 1

            if not ok:
                failures.append(
                    f"{case['id']}: {field} expected={expected!r} got={actual!r}"
                )

    total = sum(field in case["expected"] for case in cases for field in FIELDS)

    overall = sum(correct.values()) / total if total else 0.0

    print(f"Mode: {mode} | cases: {len(cases)}")

    if fallbacks:
        print(
            f"  WARNING: {fallbacks}/{len(cases)} cases "
            "fell back to rule-based extraction"
        )

    for field in FIELDS:
        field_total = sum(field in case["expected"] for case in cases)
        print(f"  {field:<12} {correct[field]}/{field_total}")
    for lang, (ok, n) in sorted(by_language.items()):
        print(f"  lang {lang:<6} {ok / n:.0%}")

    print(f"Overall: {overall:.0%}")

    if failures:
        print("\nFailures:")
        print("\n".join(f"  {failure}" for failure in failures))

    if overall < args.min_accuracy:
        print(f"\nFAILED: {overall:.0%} < required {args.min_accuracy:.0%}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
