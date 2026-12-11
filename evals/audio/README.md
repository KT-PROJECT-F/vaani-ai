# Eval audio clips

Every team member records 10 to 15 clips in their own language mix. Pair 1 uses them to test speech to text; Pair 2 collects and labels them.

- Format: `.webm`, `.m4a`, `.mp3` or `.wav`, under 30 seconds
- Name: `<language>-<speaker>-<number>.<ext>`, for example `te-pavan-001.webm`
- Add one line per clip to `labels.jsonl`: `{"file": "te-pavan-001.webm", "transcript": "...", "expected": {...}}`
- Record in normal conditions (some background noise is good)
- Do not include real phone numbers or home addresses

## STT smoke test

The smoke test runs recorded audio clips through the existing STT service.

Run the following commands from the `backend` directory with the virtual environment activated.

### Default audio folder

```bash
python ../evals/audio/stt_smoke.py
```

### Custom audio folder

```bash
python ../evals/audio/stt_smoke.py /path/to/audio
```

The script displays the filename, STT provider, detected language and transcript for each audio clip.

If a matching entry exists in `evals/audio/labels.jsonl`, the expected transcript is also displayed.

Make sure an STT provider is configured before running the script.

The script prints a summary of processed clips and failures.

- Exit code `0`: All clips processed successfully.
- Exit code `1`: STT provider unavailable, invalid or empty folder, or processing failure.

A successful run does not guarantee transcription accuracy. Compare the actual and expected transcripts to identify recognition issues.

## STT latency benchmark

The latency benchmark measures speech-to-text latency independently for Groq Whisper and local faster-whisper.

Run the following commands from the `backend` directory with the virtual environment activated.

### Groq Whisper

```bash
python ../evals/audio/stt_latency.py --folder /path/to/audio --provider groq
```

### Local faster-whisper

```bash
python ../evals/audio/stt_latency.py --folder /path/to/audio --provider local
```

### Requirements

- Groq requires a valid `GROQ_API_KEY`.
- Local faster-whisper requires the optional local dependencies.
- Supported formats: `.webm`, `.m4a`, `.mp3` or `.wav`.

### Benchmark output

The script displays a Markdown table containing the filename, STT provider, latency in seconds, detected language and transcript for each audio clip.

The summary includes total clips, successful and failed transcriptions, median latency, maximum latency and whether the provider meets the 3-second latency target.

Missing API keys, invalid audio files and empty transcriptions are reported as errors without interrupting the remaining benchmark.

Failed transcriptions are excluded from latency statistics.

The first local transcription includes model initialization time. Subsequent requests reuse the cached model.

- Exit code `0`: All clips processed successfully.
- Exit code `1`: Invalid or empty folder, or processing failure.

A successful transcription does not guarantee transcription accuracy.

The Week 3 STT latency target is under 3 seconds per clip. A provider meets the target when all clips are processed successfully and the maximum latency is below 3 seconds.

Keep personal benchmark recordings outside the repository. Do not commit audio files.