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
