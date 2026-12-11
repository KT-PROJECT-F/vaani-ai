"""Measure speech-to-text latency for individual providers."""

import argparse
import asyncio
import statistics
import time
from pathlib import Path

from app.core.config import get_settings
from app.voice.stt import _groq_transcribe, _local_transcribe

AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".webm"}


async def benchmark(folder: Path, provider: str) -> int:
    if not folder.is_dir():
        print(f"Invalid audio folder: {folder}")
        return 1

    files = sorted(
        path
        for path in folder.iterdir()
        if path.is_file() and path.suffix.lower() in AUDIO_EXTENSIONS
    )

    if not files:
        print(f"No supported audio files found in {folder}")
        return 1

    settings = get_settings()
    latencies: list[float] = []
    failures = 0

    print("| File | Provider | Seconds | Language | Text |")
    print("| --- | --- | ---: | --- | --- |")

    for path in files:
        try:
            if provider == "groq" and not settings.groq_api_key:
                raise RuntimeError("GROQ_API_KEY is missing")

            audio = path.read_bytes()
            start = time.perf_counter()

            if provider == "groq":
                transcript = await _groq_transcribe(audio, path.name)
            else:
                transcript = await asyncio.to_thread(_local_transcribe, audio, path.name)

            elapsed = time.perf_counter() - start
            if not transcript.text.strip():
                raise RuntimeError(f"Empty transcription after {elapsed:.3f} seconds")

            latencies.append(elapsed)

            language = transcript.language or "unknown"
            text = " ".join(transcript.text.split()).replace("|", r"\|")

            print(f"| {path.name} | {transcript.provider} | {elapsed:.3f} | {language} | {text} |")

        except Exception as exc:
            failures += 1
            error = " ".join(str(exc).split()).replace("|", r"\|")
            print(f"| {path.name} | {provider} | N/A | N/A | ERROR: {error} |")

    print("\nSummary")
    print(f"Provider: {provider}")
    print(f"Total clips: {len(files)}")
    print(f"Successful: {len(latencies)}")
    print(f"Failed: {failures}")

    if latencies:
        median_latency = statistics.median(latencies)
        max_latency = max(latencies)

        print(f"Median latency: {median_latency:.3f} seconds")
        print(f"Max latency: {max_latency:.3f} seconds")

        meets_target = failures == 0 and max_latency < 3.0
        print(f"Under 3-second target: {'YES' if meets_target else 'NO'}")
    else:
        print("Median latency: N/A")
        print("Max latency: N/A")
        print("Under 3-second target: N/A")

    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure STT latency for Groq or local Whisper.")
    parser.add_argument(
        "--folder",
        type=Path,
        required=True,
        help="Folder containing audio clips.",
    )
    parser.add_argument(
        "--provider",
        choices=["groq", "local"],
        required=True,
        help="STT provider to benchmark.",
    )

    args = parser.parse_args()
    return asyncio.run(benchmark(args.folder, args.provider))


if __name__ == "__main__":
    raise SystemExit(main())
