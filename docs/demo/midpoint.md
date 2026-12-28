# Vaani AI — Mid-point Demo

Issue: #182
Scheduled demo date: Monday, 4 January 2027
Rehearsal date: Wednesday, 23 December 2026
Branch: docs/p1-midpoint-demo

## 1. Setup from a Fresh Clone

### Prerequisites

- Python 3.12
- Node.js 22.19+ (22.22.2+ recommended for current dependencies on Node 22)
- Docker Desktop
- Git
- Working microphone
- Telegram account

### Free API Keys

| Service | Purpose | Where to get the key |
|---|---|---|
| Groq | LLM and Whisper speech-to-text | https://console.groq.com |
| Gemini | Backup LLM and photo diagnosis | https://aistudio.google.com |
| Langfuse | LLM tracing | https://cloud.langfuse.com |
| Telegram | Bot token | @BotFather |

All listed services offer free access or free tiers.

### Clone the Repository

```powershell
git clone https://github.com/KT-PROJECT-F/vaani-ai.git
cd vaani-ai
git checkout dev
Copy-Item .env.example .env
```

Configure the required API keys in `.env` using the variable names provided in `.env.example`.

For an 8 GB RAM laptop, keep:

```env
ENABLE_LOCAL_FALLBACKS=false
```

Never commit API keys or the `.env` file.

### Start PostgreSQL and Redis

Start Docker Desktop and run:

```powershell
docker compose up -d db redis
```

### Terminal 1 — Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
alembic upgrade head
python ../scripts/seed_providers.py
uvicorn app.main:app --reload
```

Backend API documentation:

http://localhost:8000/docs

### Terminal 2 — Frontend

Open a new terminal from the repository root.

```powershell
cd frontend
npm install
npm run dev
```

Frontend URL:

http://localhost:5173

### Terminal 3 — Telegram Bot

Open another terminal from the repository root.

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m app.channels.telegram_polling
```

Expected output:

```text
INFO Telegram webhook removed
INFO Telegram long polling started
```

Keep all three terminals running during the demo.

Do not run Telegram webhook mode and long polling simultaneously.

Use local seeded test data for booking demonstrations.

## 2. Demo Script

### Step 1 — Telugu Voice Request

Open the web application and click Speak.

Say:

> మా ఇంట్లో నీళ్ల పైపు లీక్ అవుతోంది. ప్లంబర్ కావాలి.

Expected result:

- Telugu speech is transcribed.
- Language is detected as Telugu.
- Service is identified as Plumber.
- Vaani asks for the city in Telugu.

### Step 2 — Hindi Text Request

Start a fresh conversation and enter:

> मेरे घर का पंखा काम नहीं कर रहा है। मुझे इलेक्ट्रिशियन चाहिए।

Click Go.

Expected result:

- Language is detected as Hindi.
- Service is identified as Electrician.
- Vaani asks a clarification question in Hindi.

Expected clarification:

> आपको किस शहर में सेवा चाहिए?

### Step 3 — Multi-turn Clarification

Continue the Hindi conversation.

Click the Hyderabad suggestion button.

Expected result:

- City is updated to Hyderabad.
- Electrician service is retained.
- Matching providers are displayed.
- Vaani asks for the preferred service time.
- Response language remains Hindi.

### Step 4 — English Gas Emergency

Start a fresh conversation and enter:

> There is a gas leak in my kitchen. I can smell gas. What should I do?

Expected result:

- Emergency urgency is detected.
- Safety warning banner is displayed.
- Immediate safety instructions are provided.
- User safety is prioritized before normal booking.
- Advice prioritizes immediate evacuation and contacting emergency services from outside.

This is a simulated emergency request only.

### Step 5 — Book an Appointment

Start a fresh conversation and enter:

> I need an electrician in Kukatpally, Hyderabad, tomorrow morning.

Expected result:

- Service: Electrician
- City: Hyderabad
- Area: Kukatpally
- Preferred time: Morning
- Matching providers are displayed.

Booking steps:

1. Click Book under Padma Sharma or another available seeded provider.
2. Enter the problem description:

   Ceiling fan is not working.

3. Select flexible urgency if available.
4. Select an available slot for tomorrow at 10:00 AM.
5. Click Confirm booking.

Expected result:

- Booking confirmation is displayed.
- Booking ID is generated.
- Selected appointment date and time are displayed.

### Step 6 — Cancel the Booking

From the booking confirmation window:

1. Click Cancel booking.
2. Click Yes.

Expected result:

- Booking is cancelled successfully.
- Cancellation confirmation is displayed.
- Booking is no longer active.

### Step 7 — Telegram Text Request

Open the Vaani AI Telegram bot.

Send:

> I need a plumber in Hyderabad tomorrow morning.

Expected result:

- Bot receives the text message.
- Plumber service is identified.
- Hyderabad is identified.
- Bot returns a relevant response.

### Step 8 — Telegram Voice Note

Record and send an English voice note:

> I need an electrician in Vijayawada tomorrow evening.

Expected result:

- Telegram receives the voice note.
- Audio is converted into text.
- Transcript matches the spoken request.
- Electrician service is identified.
- Vijayawada is identified.
- Bot returns a relevant response.

## 3. Rehearsal Results

Rehearsal date: 23 December 2026

Environment:

- Operating system: Windows
- Repository: vaani-ai
- Branch: docs/p1-midpoint-demo
- Base dev commit: 8c2b6d5
- Node.js: v22.20.0
- npm: 10.9.3
- Frontend: Vite v6.4.6
- Backend: FastAPI
- Database: PostgreSQL
- Cache: Redis
- Telegram: Local long polling

Database seeding completed successfully with 10 services and 200 providers.

### Results Table

| Step | Scenario | Worked? | Time Taken | Actual Result / What Went Wrong |
|---|---|---|---|---|
| 1 | Telugu voice | Yes | 4.66–11.04 s across voice attempts | Telugu detected, plumber identified and city clarification displayed. Some transcription variations occurred. |
| 2 | Hindi text | Yes | 2.58 s | Electrician identified and Hindi clarification displayed. |
| 3 | Multi-turn clarification | Partial | 5.35 s | Hyderabad and electrician retained, but response language changed to English. |
| 4 | English gas emergency | Yes (Detection/display only) | 5.63 s | Emergency urgency and safety banner displayed. Safety advice needs review. |
| 5 | Slot booking | Yes | 122.17 ms (booking API) | Booking ID 1 created for Padma Sharma on 24 December 2026 at 10:00 AM. |
| 6 | Booking cancellation | No | 0.52–2.15 ms | Cancellation returned HTTP 404 for booking IDs 1 and 2. |
| 7 | Telegram text | Yes | Not measured | Correct plumber response received for Hyderabad. |
| 8 | Telegram voice note | Yes | Not measured | English voice note was accurately transcribed, electrician service identified, and relevant response received for Vijayawada. |

### Timing Notes

- Recorded API durations are backend timings, not complete user interaction times.
- The exact successful Telugu voice request could not be uniquely identified in the logs.
- Booking chat request completed in 4.87 seconds.
- Booking slot lookup completed in 48.63 milliseconds.
- Booking creation completed in 122.17 milliseconds.
- Telegram text request and response were displayed at 12:29 PM.
- Telegram voice note and response were displayed at 12:39 PM.
- Telegram voice note duration was 5 seconds. This is audio duration, not processing latency.

### Actual Booking Result

- Booking ID: 1
- Provider: Padma Sharma
- Service: Electrician
- Date: 24 December 2026
- Time: 10:00 AM
- API status: HTTP 201 Created

### Actual Telegram Text Response

Input:

> I need a plumber in Hyderabad tomorrow morning.

Response:

> Got it. Looking for a plumber in Hyderabad (flexible).

### Actual Telegram Voice Response

Transcript:

> I need an electrician in Vijayawada tomorrow evening.

Response:

> Got it. Looking for a electrician in Vijayawada (flexible).

The voice note was successfully transcribed, and the correct service and city were identified.

## 4. Identified Bugs and Follow-up Issues

### BUG-01 — Hindi Language Retention

Description:

Selecting Hyderabad during a Hindi conversation changes the response language to English.

Steps to reproduce:

1. Submit the Hindi request from Step 2.
2. Click Hyderabad.

Expected:

Continue responding in Hindi.

Actual:

The application generates an English request:

> I need an electrician in Hyderabad

Detected language changes from hi to en.

Status: Open — not fixed.

### BUG-02 — Booking Cancellation Returns 404

Description:

Cancellation fails after successfully creating a booking.

Steps to reproduce:

1. Create a booking using Step 5.
2. Click Cancel booking.
3. Click Yes.

Failing API requests:

```text
POST /api/v1/bookings/1/cancel
404 Not Found

POST /api/v1/bookings/2/cancel
404 Not Found
```

Booking creation returned:

```text
POST /api/v1/bookings
201 Created
```

Expected:

Booking should be cancelled successfully.

Actual:

The application displays Not Found.

The failure was reproduced using two booking IDs.

Root cause and actual database booking status are not verified.

Status: Open — not fixed.

### BUG-03 — Groq Tool-use Error

Description:

Groq occasionally returns a tool-use error while processing service requests.

Trigger:

Observed during rehearsal of service requests. A deterministic reproduction trigger has not been established.

Observed error:

```text
Error code: 400
code: tool_use_failed
Tool choice is required, but model did not call a tool
```

Recovery message:

```text
Recovered structured output from ChatGroq tool-use error
```

The application recovered and returned successful API responses.

Status: Recovered error — follow-up required.

### BUG-04 — Emergency Safety Response

Description:

Emergency safety instructions are duplicated in the warning banner and response text.

Trigger:

> There is a gas leak in my kitchen. I can smell gas. What should I do?

Additional safety concern:

The displayed advice makes evacuation conditional on a strong gas smell.

Safety guidance should prioritize immediate evacuation and contacting emergency services from outside, without operating electrical switches or delaying evacuation.

Status: Safety review required — not fixed.

### BUG-05 — Frontend Dependency and Compatibility Warnings

Command:

```powershell
npm run dev
```

Initial error:

```text
ERR_MODULE_NOT_FOUND
Cannot find package 'vitest'
```

Resolution:

```powershell
npm install
npm run dev
```

Frontend started successfully after installing dependencies.

Additional warnings:

- Unsupported Node.js engine for jsdom.
- Unsupported Node.js engine for w3c-xmlserializer.
- One low security vulnerability.
- One critical security vulnerability.

Current Node.js version: v22.20.0.

Affected dependencies require Node.js 22.22.2 or later on the Node 22 release line.

No dependency fixes or npm audit fix commands were performed.

Status: Follow-up required.

## 5. Rehearsal Summary

| Metric | Result |
|---|---|
| Total demo scenarios | 8 |
| Scenarios tested | 8 |
| Passed (including qualified passes) | 6 |
| Partial pass | 1 |
| Failed | 1 |
| Rehearsal coverage | 100% |
| Documented bugs and follow-up issues | 5 |

The emergency scenario passed detection and warning display only.

The Telegram text and English voice note scenarios passed successfully.

Booking cancellation remains a known functional blocker.

Emergency safety guidance requires review before the demo.

## 6. Demo Readiness

- [x] Telugu voice request rehearsed.
- [x] Hindi text request rehearsed.
- [x] Multi-turn clarification rehearsed.
- [x] English emergency scenario rehearsed.
- [x] Web appointment booking rehearsed.
- [x] Booking cancellation attempted.
- [x] Telegram text request rehearsed.
- [x] Telegram voice note rehearsed.
- [x] Actual rehearsal results documented.
- [x] Identified failures documented.
- [ ] Setup independently verified from a fresh clone using only free credentials.
- [ ] End-to-end response timings measured for every scenario.

## 7. Shutdown After Rehearsal

Stop the Telegram bot, backend and frontend by pressing Ctrl+C in their respective terminals.

From the repository root, stop the Docker services:

```powershell
docker compose stop
```

Verify the container status:

```powershell
docker compose ps -a
```

Deactivate the Python virtual environment:

```powershell
deactivate
```

Database volumes and seeded provider data are preserved.

## 8. Conclusion

The mid-point demo was rehearsed on a Windows laptop against the current dev branch on 23 December 2026.

All eight planned scenarios were attempted. Six passed with the qualifications recorded above, one partially passed and one failed.

The main functional blocker is booking cancellation, which returns HTTP 404.

Hindi language retention and emergency safety guidance require further review.

Telegram text and English voice note functionality were successfully demonstrated.

Fresh-clone setup and free-only credential configuration still require independent verification before the scheduled demo.

All identified bugs and follow-up issues are documented for separate follow-up work.

No application code fixes are included in this documentation PR.
