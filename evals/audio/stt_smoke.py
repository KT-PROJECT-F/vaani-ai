"""Run speech-to-text smoke tests on recorded audio clips."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.voice.stt import STTUnavailableError, transcribe  # noqa: E402

AUDIO_DIR = Path(__file__).resolve().parent
AUDIO_EXTENSIONS = {".webm", ".m4a", ".mp3", ".wav"}


def load_labels() -> dict[str, str]:
    labels = {}
    labels_file = AUDIO_DIR / "labels.jsonl"

    if labels_file.exists():
        with labels_file.open(encoding="utf-8") as file:
            for line in file:
                if line.strip():
                    label = json.loads(line)
                    labels[label["file"]] = label["transcript"]

    return labels


async def run_smoke_test(folder: Path) -> int:
    if not folder.is_dir():
        print(f"Audio folder not found: {folder}")
        return 1

    clips = sorted(
        path
        for path in folder.iterdir()
        if path.is_file() and path.suffix.lower() in AUDIO_EXTENSIONS
    )

    labels = load_labels()
    processed = 0
    failures = 0

    if not clips:
        print(f"No audio clips found in: {folder}")
        print("Summary: 0 clips processed, 0 failures")
        return 1

    for clip in clips:
        processed += 1
        print(f"\nFile: {clip.name}")

        try:
            result = await transcribe(clip.read_bytes(), clip.name)

            print(f"Provider: {result.provider}")
            print(f"Language: {result.language}")
            print(f"Transcript: {result.text}")
            print(f"Confidence: {result.confidence}")

            if clip.name in labels:
                print(f"Expected: {labels[clip.name]}")

        except STTUnavailableError as exc:
            failures += 1
            print(f"STT unavailable: {exc}")
            print(f"\nSummary: {processed} clips processed, {failures} failures")
            return 1

        except Exception as exc:
            failures += 1
            print(f"Failed: {exc}")

    print(f"\nSummary: {processed} clips processed, {failures} failures")
    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Test speech-to-text on recorded audio clips.")
    parser.add_argument(
        "folder",
        nargs="?",
        type=Path,
        default=AUDIO_DIR,
        help="Folder containing audio clips",
    )
    args = parser.parse_args()

    return asyncio.run(run_smoke_test(args.folder))


if __name__ == "__main__":
    sys.exit(main())
