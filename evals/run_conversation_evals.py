"""Run multi-turn conversation evaluations against the Vaani agent."""

import argparse
import json
import sys
from contextlib import nullcontext
from pathlib import Path
from typing import Any, get_args
from unittest.mock import patch

BACKEND_PATH = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_PATH))

from langgraph.checkpoint.memory import MemorySaver  # noqa: E402
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer  # noqa: E402

from app.agent.graph import build_graph  # noqa: E402
from app.agent.schemas import Language, ServiceType  # noqa: E402
from app.agent.state import AgentState, ProviderResult  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.llm.router import make_structured_extractor  # noqa: E402

FIELDS = ("service", "city", "time_window", "language")
LANGUAGES = ("en", "te", "hi", "mixed")


def load_cases(path: Path) -> list[dict[str, Any]]:
    """Load and validate conversation cases from a JSONL file."""
    cases: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    with path.open(encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            try:
                case = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_number}: {exc}") from exc

            if not isinstance(case, dict):
                raise ValueError(f"Line {line_number}: case must be an object")

            case_id = case.get("id")
            language = case.get("language")
            turns = case.get("turns")

            if not isinstance(case_id, str) or not case_id:
                raise ValueError(f"Line {line_number}: missing conversation id")

            if case_id in seen_ids:
                raise ValueError(f"Line {line_number}: duplicate id {case_id}")

            if language not in LANGUAGES:
                raise ValueError(f"Line {line_number}: unsupported language {language}")

            if not isinstance(turns, list) or not 2 <= len(turns) <= 4:
                raise ValueError(f"Line {line_number}: each conversation needs 2–4 turns")

            for turn_number, turn in enumerate(turns, start=1):
                if not isinstance(turn, dict) or not isinstance(turn.get("message"), str):
                    raise ValueError(f"{case_id}, turn {turn_number}: missing message")

                expected = turn.get("expected")
                if not isinstance(expected, dict):
                    raise ValueError(f"{case_id}, turn {turn_number}: missing expected object")

                missing = set(FIELDS) - expected.keys()
                if missing:
                    raise ValueError(
                        f"{case_id}, turn {turn_number}: missing expected fields {sorted(missing)}"
                    )

                if expected["service"] not in get_args(ServiceType):
                    raise ValueError(
                        f"{case_id}, turn {turn_number}: invalid expected service "
                        f"{expected['service']!r}"
                    )

                if expected["language"] not in get_args(Language):
                    raise ValueError(
                        f"{case_id}, turn {turn_number}: invalid expected language "
                        f"{expected['language']!r}"
                    )

                if expected["city"] is not None and not isinstance(expected["city"], str):
                    raise ValueError(
                        f"{case_id}, turn {turn_number}: expected city must be a string or null"
                    )

                if expected["time_window"] is not None and not isinstance(
                    expected["time_window"], str
                ):
                    raise ValueError(
                        f"{case_id}, turn {turn_number}: "
                        "expected time_window must be a string or null"
                    )

            seen_ids.add(case_id)
            cases.append(case)

    if not cases:
        raise ValueError("Dataset contains no conversation cases")

    return cases


def empty_provider_searcher(
    service: str,
    city: str,
    area: str | None,
) -> list[ProviderResult]:
    """Prevent evaluation runs from querying the provider database."""
    return []


def llm_credentials_configured() -> bool:
    """Check whether at least one supported LLM provider is configured."""
    settings = get_settings()
    return bool(settings.groq_api_key or settings.google_api_key)


def run_conversations(
    cases: list[dict[str, Any]],
    use_llm: bool = False,
) -> list[dict[str, Any]]:
    """Run each conversation with isolated in-memory checkpointing."""
    extractor = make_structured_extractor() if use_llm else None

    serializer = JsonPlusSerializer(
        allowed_msgpack_modules=[
            ("app.agent.schemas", "ServiceRequest"),
        ],
    )

    graph = build_graph(
        extractor=extractor,
        checkpointer=MemorySaver(serde=serializer),
        provider_searcher=empty_provider_searcher,
    )

    results: list[dict[str, Any]] = []

    # Keep the production language node in both modes.
    # Default mode disables only its external LLM language-detection call.
    language_patch = (
        nullcontext()
        if use_llm
        else patch(
            "app.agent.nodes.language.llm_detect_language",
            return_value=None,
        )
    )

    with language_patch:
        for case in cases:
            thread_id = f"conversation-eval-{case['id']}"
            config = {"configurable": {"thread_id": thread_id}}

            for turn_number, turn in enumerate(case["turns"], start=1):
                result = graph.invoke(
                    {"message": turn["message"]},
                    config=config,
                )
                state = AgentState(**result)
                request = state.get("request")

                actual = {
                    "service": request.service if request else "unknown",
                    "city": request.city if request else None,
                    "time_window": request.time_window if request else None,
                    "language": state.get("language"),
                }

                results.append(
                    {
                        "conversation_id": case["id"],
                        "conversation_language": case["language"],
                        "turn_number": turn_number,
                        "message": turn["message"],
                        "expected": turn["expected"],
                        "actual": actual,
                    }
                )

    return results


def score_results(
    results: list[dict[str, Any]],
) -> dict[str, Any]:
    """Calculate accuracy per field and per conversation language."""
    totals = {field: 0 for field in FIELDS}
    correct = {field: 0 for field in FIELDS}

    language_totals = {language: {field: 0 for field in FIELDS} for language in LANGUAGES}
    language_correct = {language: {field: 0 for field in FIELDS} for language in LANGUAGES}

    failures: list[dict[str, Any]] = []

    for result in results:
        language = result["conversation_language"]
        mismatches: dict[str, dict[str, Any]] = {}

        for field in FIELDS:
            expected = result["expected"][field]
            actual = result["actual"][field]

            totals[field] += 1
            language_totals[language][field] += 1

            if expected == actual:
                correct[field] += 1
                language_correct[language][field] += 1
            else:
                mismatches[field] = {
                    "expected": expected,
                    "actual": actual,
                }

        if mismatches:
            failures.append(
                {
                    "conversation_id": result["conversation_id"],
                    "turn_number": result["turn_number"],
                    "message": result["message"],
                    "mismatches": mismatches,
                }
            )

    return {
        "total_turns": len(results),
        "totals": totals,
        "correct": correct,
        "language_totals": language_totals,
        "language_correct": language_correct,
        "failures": failures,
    }


def accuracy(correct: int, total: int) -> str:
    """Format an accuracy percentage."""
    if total == 0:
        return "N/A"

    return f"{correct / total * 100:.1f}%"


def print_report(report: dict[str, Any], mode: str) -> None:
    """Print evaluation mode, field accuracy, language accuracy, and failures."""
    print(f"\nEvaluation mode: {mode}")
    print(f"Conversation evaluation: {report['total_turns']} turns")

    print("\nAccuracy by field:")
    for field in FIELDS:
        print(
            f"  {field:12} "
            f"{report['correct'][field]}/{report['totals'][field]} "
            f"({accuracy(report['correct'][field], report['totals'][field])})"
        )

    print("\nAccuracy by language:")
    for language in LANGUAGES:
        print(f"  {language}:")
        for field in FIELDS:
            correct = report["language_correct"][language][field]
            total = report["language_totals"][language][field]
            print(f"    {field:12} {correct}/{total} ({accuracy(correct, total)})")

    failures = report["failures"]
    print(f"\nFailed turns: {len(failures)}")

    for failure in failures:
        print(
            f"\n  {failure['conversation_id']} turn {failure['turn_number']}: {failure['message']}"
        )
        for field, mismatch in failure["mismatches"].items():
            print(f"    {field}: expected={mismatch['expected']!r}, actual={mismatch['actual']!r}")


def main() -> None:
    """Run the conversation evaluation and return failure status when needed."""
    parser = argparse.ArgumentParser(description="Run multi-turn Vaani conversation evaluations")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path(__file__).resolve().parent / "conversations.jsonl",
        help="Path to the conversation JSONL dataset",
    )
    parser.add_argument(
        "--llm",
        action="store_true",
        help="Use configured LLM extraction and language detection",
    )
    args = parser.parse_args()

    cases = load_cases(args.dataset)

    if args.llm:
        if llm_credentials_configured():
            mode = "LLM REQUESTED (credentials configured; provider execution not guaranteed)"
        else:
            mode = "RULE-BASED FALLBACK (LLM requested, but no provider credentials configured)"
    else:
        mode = "RULE-BASED"

    results = run_conversations(cases, use_llm=args.llm)
    report = score_results(results)
    print_report(report, mode)

    if report["failures"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
