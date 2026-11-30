"""Run the extraction eval suite.

Run from the project root:
    python evals/run_evals.py
    python evals/run_evals.py --min-accuracy 0.85

Uses the LLM extractor if keys are set, otherwise rule-based extraction.
Reports LLM-only accuracy separately from hybrid accuracy.
"""

import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.agent.nodes.extract import rule_based_extract  # noqa: E402
from app.agent.schemas import ServiceRequest  # noqa: E402
from app.llm.router import make_structured_extractor  # noqa: E402

DATASET = Path(__file__).resolve().parent / "dataset.jsonl"
FIELDS = ["service", "urgency", "city"]
REQUEST_DELAY_SECONDS = 12


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--min-accuracy", type=float, default=0.0)
    args = parser.parse_args()

    extractor = make_structured_extractor()
    mode = "llm" if extractor else "rule-based"

    cases = [
        json.loads(line)
        for line in DATASET.read_text(encoding="utf-8").splitlines()
        if line
    ]

    hybrid_correct: dict[str, int] = defaultdict(int)
    llm_correct: dict[str, int] = defaultdict(int)
    by_language: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    failures: list[str] = []

    fallbacks = 0
    llm_successes = 0

    for index, case in enumerate(cases):
        if extractor:
            if index > 0:
                print(
                    f"Waiting {REQUEST_DELAY_SECONDS}s before next LLM request..."
                )
                time.sleep(REQUEST_DELAY_SECONDS)

            try:
                result: ServiceRequest = extractor(case["text"])
                llm_successes += 1
                is_llm_result = True
            except Exception as exc:  # noqa: BLE001
                print(
                    f"WARNING {case['id']}: LLM extraction failed ({exc}); "
                    "using rule-based"
                )
                result = rule_based_extract(case["text"])
                fallbacks += 1
                is_llm_result = False
        else:
            result = rule_based_extract(case["text"])
            is_llm_result = False

        for field in FIELDS:
            ok = getattr(result, field) == case["expected"][field]
            hybrid_correct[field] += ok

            by_language[case["language"]][0] += ok
            by_language[case["language"]][1] += 1

            if is_llm_result:
                llm_correct[field] += ok

            if not ok:
                failures.append(
                    f"{case['id']}: {field} "
                    f"expected={case['expected'][field]!r} "
                    f"got={getattr(result, field)!r}"
                )

    total = len(cases) * len(FIELDS)
    hybrid_overall = sum(hybrid_correct.values()) / total

    print(f"\nMode: {mode} | cases: {len(cases)}")

    if extractor:
        print(f"  Successful LLM responses: {llm_successes}/{len(cases)}")
        print(f"  Rule-based fallbacks: {fallbacks}/{len(cases)}")

        if llm_successes:
            llm_total = llm_successes * len(FIELDS)
            llm_overall = sum(llm_correct.values()) / llm_total

            print("\nLLM-only accuracy (successful LLM responses):")
            for field in FIELDS:
                print(
                    f"  {field:<10} "
                    f"{llm_correct[field] / llm_successes:.0%}"
                )
            print(f"  Overall: {llm_overall:.0%}")
        else:
            print("\nNo successful LLM responses; LLM accuracy unavailable.")

    print("\nHybrid accuracy (LLM + rule-based fallbacks):")
    for field in FIELDS:
        print(f"  {field:<10} {hybrid_correct[field] / len(cases):.0%}")

    for lang, (ok, n) in sorted(by_language.items()):
        print(f"  lang {lang:<6} {ok / n:.0%}")

    print(f"  Overall: {hybrid_overall:.0%}")

    if failures:
        print("\nHybrid result mismatches:")
        print("\n".join(f"  {failure}" for failure in failures))

    if hybrid_overall < args.min_accuracy:
        print(
            f"\nFAILED: {hybrid_overall:.0%} "
            f"< required {args.min_accuracy:.0%}"
        )
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
