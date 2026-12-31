# Vaani AI 2.0

Speak a home-service request in Telugu, English, Hindi or a mix. Vaani understands it, finds a provider, books a slot and confirms in your language.

## Team

| Pair | Members | Owns |
|---|---|---|
| Pair 1: Voice and channels | Pavan, Lakshmi Prasanna | `backend/app/voice/`, `backend/app/channels/` |
| Pair 2: Agent core and evals | Hemalatha, Mathan | `backend/app/agent/`, `backend/app/llm/`, `evals/` |
| Pair 3: Backend, tools and DevOps | Rajesh, Naveen | `backend/app/api/`, `backend/app/db/`, `backend/app/tools/`, `backend/app/workers/`, CI, Docker |
| Pair 4: Frontend | Sai Divya, Sujitha | `frontend/` |

## Architecture

```
React web app / React admin / Telegram bot
                 |
          FastAPI backend
       /         |          \
 Voice service  LangGraph agent  ->  LLM router (Groq -> Gemini -> Ollama)
                 |
            Agent tools
                 |
  PostgreSQL   Redis + ARQ   Langfuse Cloud
```

See `docs/architecture.md` for details.

## Prerequisites

- Python 3.12
- Node.js 22.19+
- Docker Desktop
- Git

## Free accounts you need (no credit card)

| Service | Used for | Get a key |
|---|---|---|
| Groq | Main LLM and Whisper speech to text | https://console.groq.com |
| Google AI Studio | Gemini Flash (backup LLM, photo diagnosis) | https://aistudio.google.com |
| Langfuse Cloud (Hobby) | Tracing LLM calls | https://cloud.langfuse.com |
| Telegram BotFather | Telegram bot token (week 6) | Message `@BotFather` in Telegram |

The app still starts without any keys. The agent then uses a simple rule-based extractor so you can build and test everything else.

## Quick start

```bash
git clone https://github.com/KT-PROJECT-F/vaani-ai.git
cd vaani-ai
git checkout dev
cp .env.example .env          # fill in your keys

# 1. Start Postgres and Redis
docker compose up -d db redis

# 2. Backend
cd backend
python -m venv .venv
source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
alembic upgrade head
python ../scripts/seed_providers.py
uvicorn app.main:app --reload
# API docs: http://localhost:8000/docs

# 3. Frontend (new terminal)
cd frontend
npm install
npm run dev
# App: http://localhost:5173
```

Or run everything in Docker: `docker compose up --build`.

## Common commands

```bash
make up        # start db + redis
make test      # backend tests
make lint      # ruff + mypy
make evals     # run the eval suite
make seed      # seed providers
```

## Laptop notes

- **8 GB RAM:** use Groq and Gemini only. Keep `ENABLE_LOCAL_FALLBACKS=false`. Run only `db` and `redis` in Docker.
- **16 GB RAM:** you can set `ENABLE_LOCAL_FALLBACKS=true` and install Ollama and faster-whisper (`pip install -e ".[local]"`).
- **No laptop:** open the repo in GitHub Codespaces (green "Code" button, then "Codespaces").

## How we work

Read `CONTRIBUTING.md` before your first PR.

Follow docs/daily-workflow.md every day.

## Telegram bot — Local long polling

Run the Telegram bot locally without a public webhook URL,
ngrok or deployment.

### Setup

1. Create a Telegram bot using `@BotFather`.
2. Set `TELEGRAM_BOT_TOKEN` in the project `.env` file.
3. Start PostgreSQL and Redis:

   ```bash
   docker compose up -d db redis
   ```

4. Activate the backend virtual environment.

### Run the bot

```bash
cd backend
python -m app.channels.telegram_polling
```

Open your bot in Telegram and send a text message or voice note.

The polling module:

- Removes the existing webhook on startup.
- Fetches updates using `getUpdates` with a 30-second timeout.
- Reuses the existing Telegram webhook handler for text and voice.
- Tracks update offsets to prevent duplicate processing within a session.
- Retries failed requests with exponential backoff capped at 30 seconds.
- Handles individual update failures without stopping the bot.
- Keeps the bot token out of polling logs.

Press `Ctrl+C` to stop the bot.

**Note:** Do not run webhook mode and long polling simultaneously
using the same bot token. Starting polling removes the existing webhook.

### Run polling tests

```bash
cd backend
python -m pytest tests/test_telegram_polling.py -v
```

## Telegram bot — Webhook mode

Use webhook mode when the backend is deployed with a public HTTPS URL.

### Setup

1. Set `TELEGRAM_BOT_TOKEN` in the project `.env` file.
2. Generate a secure webhook secret:

   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

3. Set `TELEGRAM_WEBHOOK_SECRET` to the generated value in `.env`.
4. Set `APP_ENV=production` for production deployments.
5. Start the backend and ensure its public HTTPS URL is reachable.

### Register the webhook

```bash
cd backend
python -m app.channels.telegram_set_webhook https://your-domain.com/telegram/webhook
```

Telegram sends the configured secret in the
`X-Telegram-Bot-Api-Secret-Token` header.

### Authentication behavior

- Missing or incorrect headers return HTTP 403 when a secret is configured.
- Without a configured secret, requests are accepted only when
  `APP_ENV=development`.
- Production and all other environments reject requests with HTTP 403
  if the secret is missing.
- Unauthorized requests are rejected before the agent runs.
- Bot tokens and webhook secrets are not logged.

Never commit bot tokens, webhook secrets or `.env` files.

Long polling does not require the webhook authentication header.
Do not run webhook mode and long polling simultaneously with the
same bot token.