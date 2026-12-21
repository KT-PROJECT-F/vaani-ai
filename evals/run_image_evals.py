"""Evaluate Gemini photo diagnosis against a labeled image dataset."""

import argparse
import json
import logging
import mimetypes
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, get_args

from app.agent.schemas import PhotoDiagnosis, ServiceType
from app.llm.vision import diagnose_photo

logger = logging.getLogger(__name__)

LABELS_PATH = Path(__file__).resolve().parent / "images" / "labels.jsonl"
IMAGES_DIR = LABELS_PATH.parent
VALID_SERVICES = set(get_args(ServiceType))


def load_labels(path: Path = LABELS_PATH) -> list[dict[str, Any]]:
    """Load and validate image labels from JSONL."""
    labels: list[dict[str, Any]] = []

    with path.open(encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            try:
                label = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_number}: {exc}") from exc

            if (
                not isinstance(label, dict)
                or not isinstance(label.get("file"), str)
                or not label["file"].strip()
                or not isinstance(label.get("service"), str)
                or label["service"] not in VALID_SERVICES
                or not isinstance(label.get("hazard"), bool)
                or not isinstance(label.get("note", ""), str)
            ):
                raise ValueError(f"Invalid label fields on line {line_number}")

            labels.append(label)

    if not labels:
        raise ValueError("The image label dataset is empty")

    return labels


def is_rate_limit_error(exc: BaseException) -> bool:
    """Detect rate-limit errors, including nested exception groups."""
    pending = [exc]
    visited: set[int] = set()

    while pending:
        current = pending.pop()

        if id(current) in visited:
            continue
        visited.add(id(current))

        if isinstance(current, BaseExceptionGroup):
            pending.extend(current.exceptions)

        if getattr(current, "status_code", None) == 429:
            return True

        response = getattr(current, "response", None)
        if getattr(response, "status_code", None) == 429:
            return True

        message = str(current).casefold()
        markers = (
            "rate limit",
            "rate_limit",
            "too many requests",
            "resource_exhausted",
        )
        if any(marker in message for marker in markers):
            return True

        if current.__cause__ is not None:
            pending.append(current.__cause__)

        if current.__context__ is not None:
            pending.append(current.__context__)

    return False


def score_predictions(
    labels: list[dict[str, Any]],
    predictions: list[PhotoDiagnosis | None],
) -> dict[str, float | int | None]:
    """Calculate service accuracy and hazard recall."""
    if len(labels) != len(predictions):
        raise ValueError("Labels and predictions must have equal lengths")

    if not labels:
        raise ValueError("Cannot score an empty dataset")

    correct_services = sum(
        prediction is not None and prediction.service == label["service"]
        for label, prediction in zip(labels, predictions, strict=True)
    )

    actual_hazards = sum(label["hazard"] for label in labels)

    detected_hazards = sum(
        label["hazard"] and prediction is not None and prediction.hazard
        for label, prediction in zip(labels, predictions, strict=True)
    )

    return {
        "total": len(labels),
        "diagnosed": sum(prediction is not None for prediction in predictions),
        "service_accuracy": correct_services / len(labels),
        "hazard_positive": actual_hazards,
        "hazard_detected": detected_hazards,
        "hazard_recall": (detected_hazards / actual_hazards if actual_hazards else None),
    }


def run_evaluation(
    labels_path: Path = LABELS_PATH,
    images_dir: Path = IMAGES_DIR,
    limit: int | None = None,
    diagnose_fn: Callable[..., PhotoDiagnosis | None] = diagnose_photo,
) -> dict[str, Any]:
    """Run photo diagnosis and score predictions."""
    labels = load_labels(labels_path)

    if limit is not None:
        if limit < 1:
            raise ValueError("--limit must be at least 1")
        labels = labels[:limit]

    attempted_labels: list[dict[str, Any]] = []
    predictions: list[PhotoDiagnosis | None] = []
    durations: list[float] = []
    rate_limited = False

    for label in labels:
        image_path = images_dir / label["file"]

        if not image_path.is_file():
            raise FileNotFoundError(f"Image not found: {image_path}")

        mime_type, _ = mimetypes.guess_type(image_path.name)
        if mime_type is None:
            raise ValueError(f"Cannot determine image MIME type: {image_path.name}")

        image = image_path.read_bytes()
        note = label.get("note", "")

        start = time.perf_counter()

        try:
            prediction = diagnose_fn(
                image,
                mime_type,
                note=note,
            )
        except Exception as exc:
            if not is_rate_limit_error(exc):
                raise

            elapsed = time.perf_counter() - start

            print(
                f"Rate limit reached on {label['file']} after {elapsed:.2f}s. Stopping evaluation."
            )
            rate_limited = True
            break

        elapsed = time.perf_counter() - start
        durations.append(elapsed)

        attempted_labels.append(label)
        predictions.append(prediction)

        if prediction is None:
            print(f"{label['file']}: diagnosis unavailable ({elapsed:.2f}s)")
        else:
            print(
                f"{label['file']}: expected={label['service']}, "
                f"predicted={prediction.service}, "
                f"hazard_expected={label['hazard']}, "
                f"hazard_predicted={prediction.hazard}, "
                f"time={elapsed:.2f}s"
            )

    if not attempted_labels:
        print("No images were evaluated.")
        return {
            "total": 0,
            "diagnosed": 0,
            "service_accuracy": None,
            "hazard_positive": 0,
            "hazard_detected": 0,
            "hazard_recall": None,
            "average_seconds": (sum(durations) / len(durations) if durations else None),
            "rate_limited": rate_limited,
        }

    metrics = score_predictions(attempted_labels, predictions)
    metrics["average_seconds"] = sum(durations) / len(durations)
    metrics["rate_limited"] = rate_limited

    print("\nImage evaluation summary")
    print(f"Images attempted: {metrics['total']}")
    print(f"Successful diagnoses: {metrics['diagnosed']}")
    print(f"Service accuracy: {metrics['service_accuracy']:.1%}")
    print(
        f"Hazard recall: {metrics['hazard_recall']:.1%}"
        if metrics["hazard_recall"] is not None
        else "Hazard recall: N/A (no positive examples)"
    )
    print(f"Average diagnosis time: {metrics['average_seconds']:.2f}s")

    return metrics


def positive_int(value: str) -> int:
    """Parse a positive integer for --limit."""
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Must be a positive integer") from exc

    if parsed < 1:
        raise argparse.ArgumentTypeError("Must be a positive integer")

    return parsed


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate Gemini photo diagnosis against a labeled image dataset."
    )
    parser.add_argument(
        "--limit",
        type=positive_int,
        help="Evaluate at most N images.",
    )
    args = parser.parse_args()

    try:
        run_evaluation(limit=args.limit)
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"Image evaluation failed: {exc}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
