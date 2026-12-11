"""Run the extraction eval suite.

Run from the backend folder:
    python ../evals/run_evals.py [--min-accuracy 0.85] [--delay 1]
    [--max-fallback-ratio 0.2] [--json ../evals/results.json]

Uses the configured LLM extractor when available, otherwise rule-based extraction.
Rate-limit errors are retried unless the daily token limit is exhausted.
"""

import argparse
import json
import sys
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.agent.nodes.extract import rule_based_extract
from app.agent.schemas import ServiceRequest
from app.llm.router import make_structured_extractor

DATASET = Path(__file__).resolve().parent / "dataset.jsonl"
FIELDS = ["service", "urgency", "city", "area", "time_window"]
MAX_RETRIES = 3


@dataclass(frozen=True)
class ExtractionResult:
    """Named result returned by the extraction retry handler."""

    result: ServiceRequest | None
    retries: int
    failed: bool
    daily_limit: bool


def _exception_tree(exc: BaseException):
    """Yield an exception and all nested or chained exceptions."""
    pending = [exc]
    seen: set[int] = set()

    while pending:
        current = pending.pop()

        if id(current) in seen:
            continue

        seen.add(id(current))
        yield current

        if isinstance(current, BaseExceptionGroup):
            pending.extend(current.exceptions)

        if current.__cause__ is not None:
            pending.append(current.__cause__)
        elif current.__context__ is not None:
            pending.append(current.__context__)


def is_rate_limit_error(exc: Exception) -> bool:
    """Check nested and chained exceptions for rate-limit errors."""
    for current in _exception_tree(exc):
        status_code = getattr(current, "status_code", None)
        response = getattr(current, "response", None)
        response_status = getattr(response, "status_code", None)
        message = str(current).casefold()

        if (
            status_code == 429
            or response_status == 429
            or "rate limit" in message
            or "rate_limit" in message
            or "too many requests" in message
        ):
            return True

    return False


def is_daily_limit_error(exc: Exception) -> bool:
    """Check nested and chained exceptions for daily token-limit errors."""
    for current in _exception_tree(exc):
        message = str(current).casefold().replace("_", " ")

        if (
            "tokens per day" in message
            and isinstance(current, Exception)
            and is_rate_limit_error(current)
        ):
            return True

    return False


def extract_with_retries(
    extract: Callable[[str], ServiceRequest],
    text: str,
    case_id: str,
    sleep: Callable[[float], None] | None = None,
) -> ExtractionResult:
    """Retry per-minute rate limits and identify daily-limit exhaustion."""
    sleep = sleep or time.sleep
    retries = 0

    while True:
        try:
            return ExtractionResult(
                result=extract(text),
                retries=retries,
                failed=False,
                daily_limit=False,
            )
        except Exception as exc:  # noqa: BLE001
            if is_daily_limit_error(exc):
                print(
                    f"WARNING {case_id}: Groq daily token limit exhausted; "
                    "skipping further LLM calls."
                )
                return ExtractionResult(
                    result=None,
                    retries=retries,
                    failed=True,
                    daily_limit=True,
                )

            if not is_rate_limit_error(exc) or retries >= MAX_RETRIES:
                print(f"WARNING {case_id}: LLM extraction failed ({exc})")
                return ExtractionResult(
                    result=None,
                    retries=retries,
                    failed=True,
                    daily_limit=False,
                )

            retries += 1
            wait = 2 ** (retries - 1)
            print(f"RETRY {case_id}: rate limit; attempt {retries}/{MAX_RETRIES}, waiting {wait}s")
            sleep(wait)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--min-accuracy", type=float, default=0.0)
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--max-fallback-ratio", type=float, default=0.2)
    parser.add_argument(
        "--json",
        type=Path,
        default=None,
        help="Write evaluation results to a JSON file",
    )
    args = parser.parse_args()

    if args.delay < 0:
        parser.error("--delay must be non-negative")
    if not 0 <= args.max_fallback_ratio <= 1:
        parser.error("--max-fallback-ratio must be between 0 and 1")

    extractor = make_structured_extractor()
    mode = "llm" if extractor else "rule-based"
    extract = extractor or rule_based_extract

    cases = [json.loads(line) for line in DATASET.read_text(encoding="utf-8").splitlines() if line]

    correct: dict[str, int] = defaultdict(int)
    by_language: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    by_language_field: dict[str, dict[str, list[int]]] = defaultdict(
        lambda: defaultdict(lambda: [0, 0])
    )

    failures: list[str] = []
    fallbacks = 0
    retried_cases = 0
    total_retries = 0
    daily_limit_reached = False

    for index, case in enumerate(cases):
        if mode == "llm":
            if daily_limit_reached:
                # The daily quota is exhausted; skip all further LLM calls.
                extraction = ExtractionResult(
                    result=None,
                    retries=0,
                    failed=True,
                    daily_limit=False,
                )
            else:
                extraction = extract_with_retries(
                    extract,
                    case["text"],
                    case["id"],
                )

            result = extraction.result
            retries = extraction.retries
            failed = extraction.failed

            if extraction.daily_limit:
                daily_limit_reached = True

            total_retries += retries
            retried_cases += retries > 0

            if failed:
                result = rule_based_extract(case["text"])
                fallbacks += 1
        else:
            result = extract(case["text"])

        for field in FIELDS:
            if field not in case["expected"]:
                continue

            expected = case["expected"][field]
            actual = getattr(result, field)

            if field == "area":
                ok = (actual or "").strip().casefold() == (expected or "").strip().casefold()
            else:
                ok = actual == expected

            correct[field] += ok
            by_language[case["language"]][0] += ok
            by_language[case["language"]][1] += 1

            by_language_field[case["language"]][field][0] += ok
            by_language_field[case["language"]][field][1] += 1

            if not ok:
                failures.append(f"{case['id']}: {field} expected={expected!r} got={actual!r}")

        if mode == "llm" and not daily_limit_reached and index < len(cases) - 1 and args.delay:
            time.sleep(args.delay)

    total = sum(field in case["expected"] for case in cases for field in FIELDS)
    overall = sum(correct.values()) / total if total else 0.0
    fallback_ratio = fallbacks / len(cases) if cases else 0.0

    print(f"Mode: {mode} | cases: {len(cases)}")
    print(f"  Cases requiring retries: {retried_cases}")
    print(f"  Total retry attempts:    {total_retries}")
    print(f"  Fallback cases:          {fallbacks}/{len(cases)}")
    print(f"  Fallback ratio:          {fallback_ratio:.1%}")
    print(f"  Groq daily limit hit:    {'yes' if daily_limit_reached else 'no'}")

    for field in FIELDS:
        field_total = sum(field in case["expected"] for case in cases)
        print(f"  {field:<12} {correct[field]}/{field_total}")

    for lang, (ok, n) in sorted(by_language.items()):
        print(f"  lang {lang:<6} {ok / n:.0%}")

    print("\nLanguage accuracy by field")

    column_width = 14
    print(f"{'Language':<10}" + "".join(f"{field:<{column_width}}" for field in FIELDS))

    for lang in sorted(by_language_field):
        row = f"{lang:<10}"
        for field in FIELDS:
            ok, n = by_language_field[lang][field]
            row += f"{f'{ok}/{n}':<{column_width}}"
        print(row)

    if args.json is not None:
        report = {
            "mode": mode,
            "case_count": len(cases),
            "overall_accuracy": overall,
            "daily_limit_reached": daily_limit_reached,
            "fallback_cases": fallbacks,
            "languages": {
                lang: {
                    field: {
                        "correct": by_language_field[lang][field][0],
                        "total": by_language_field[lang][field][1],
                    }
                    for field in FIELDS
                }
                for lang in sorted(by_language_field)
            },
        }

        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(report, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"\nJSON report written to: {args.json}")

    print(f"\nOverall: {overall:.0%}")

    if failures:
        print("\nFailures:")
        print("\n".join(f"  {failure}" for failure in failures))

    if overall < args.min_accuracy:
        print(f"\nFAILED: {overall:.0%} < required {args.min_accuracy:.0%}")
        return 1

    if mode == "llm" and fallback_ratio > args.max_fallback_ratio:
        print(
            f"\nFAILED: fallback ratio {fallback_ratio:.1%} exceeds "
            f"maximum {args.max_fallback_ratio:.1%}"
        )
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
