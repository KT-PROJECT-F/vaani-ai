# Contributing

Step-by-step daily guide: docs/daily-workflow.md

## Branches

- Branch from `dev` and open PRs into `dev`. Only the mentor merges `dev` into `main`. Nobody pushes directly to `dev` or `main`.
- Create a branch per task: `<type>/<pair>-<short-topic>`
  - `feat/p1-voice-endpoint`
  - `fix/p3-booking-double-slot`
  - `docs/p2-prompt-guide`

## Commits

Use conventional commits:

```
feat: add clarify node
fix: handle empty transcript
docs: explain eval format
test: add booking tool tests
refactor: split llm router
chore: bump dependencies
```

## Pull requests

1. One task per PR. Keep it small (under ~400 changed lines when possible).
2. Link the GitHub issue (`Closes #12`).
3. Fill in the PR template.
4. CI must be green.
5. One review from a different pair is required. Changes in `backend/app/agent/` or `backend/app/agent/prompts/` also need a mentor review.
6. The author squash-merges into `dev` after approval and green CI. The mentor merges `dev` into `main` before each Monday demo.

Backend and frontend CI run on every pull request. Extraction evals run only when a
pull request or a push to `dev` changes files under `backend/app/agent/`,
`backend/app/llm/`, `evals/`, `.github/workflows/evals.yml`, or
`backend/app/core/config.py`. `config.py` is included because model credentials and
runtime settings can affect eval behavior. The workflow file is included so workflow
changes are themselves validated. Backend tests and other CI checks continue to run
in the regular CI workflow. The eval workflow can also be started manually from the
GitHub Actions tab.

## Definition of done

- Code merged to `dev`
- Tests added or updated
- `ruff` and `mypy` pass (`eslint` for frontend)
- Docs updated if behavior changed
- Eval score is not lower than before (for agent changes)

## Rhythm

- Daily standup: 15 minutes (yesterday, today, blockers)
- Weekly demo: every Monday
- Work is tracked on the GitHub Projects board, one issue per task

## Code style

- Python: type hints everywhere, `ruff format`, small functions, no secrets in code
- Settings come from `app/core/config.py`, never `os.getenv` scattered around
- Every external call (LLM, STT, TTS, Telegram) needs a timeout and a fallback
- Frontend: TypeScript strict mode, components in `src/components/`, API calls only through `src/api/`

## API keys

Each person uses their own free keys. Never use or ask for someone else's key, and never use the CI key locally.

- Groq: create a key at console.groq.com (API Keys)
- Gemini: create a key at aistudio.google.com/apikey
- Copy `.env.example` to `.env` in the repo root and set `GROQ_API_KEY` and `GOOGLE_API_KEY`
- Codespaces: add the keys as personal Codespaces secrets in your GitHub settings instead of a file
- The app works with no keys (rule-based path), so a missing key never blocks you from running tests

Free tiers have a daily limit per account. If you hit it, the app falls back to the next provider and then to rule-based extraction; this is expected, not a bug.

Never commit `.env` or paste a key in an issue, PR, commit or chat. If a key leaks, delete it in the provider's console, create a new one, and follow "I committed .env or a secret" in `docs/daily-workflow.md`.

CI uses its own keys, stored as repository secrets. Only the mentor changes them.

## Architecture decisions

Big decisions (new library, new service, schema change) get a short ADR in `docs/adr/`. Copy `0001-record-architecture-decisions.md` as a template.
