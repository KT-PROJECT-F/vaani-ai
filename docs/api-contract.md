# API Contract

The backend is the source of truth. FastAPI generates the OpenAPI specification automatically.

- Interactive documentation: http://localhost:8000/docs
- Raw OpenAPI specification: http://localhost:8000/openapi.json
- Exported specification: `docs/openapi.json`

Export the specification after API changes:

```bash
curl http://localhost:8000/openapi.json -o docs/openapi.json
```

## Request IDs

Every response includes an `X-Request-ID` header. Clients may send an `X-Request-ID`
containing 1–64 letters, digits, or hyphens; valid values are echoed in the response.
If the header is missing or invalid, the API generates a UUID4. Request IDs are included
in application and access log lines. Browsers can read the response header because it is
exposed through CORS.

## 1. GET /health

Checks whether the backend is running.

**Request**

```bash
curl -i http://localhost:8000/health
```

**Success response — HTTP 200**

```json
{
  "status": "ok",
  "env": "development"
}
```

## 2. POST /api/v1/chat

Sends a text message to the Vaani AI assistant.

### Request

```bash
curl -i -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"I need a plumber in Vijayawada"}'
```

**Request fields**

| Field | Type | Required | Description |
|---|---|---|---|
| message | string | Yes | Message between 1 and 2000 characters |
| session_id | UUID | No | Existing chat session identifier |

### Chat session support

The `/chat` endpoint supports persistent session identifiers.

**Session behavior**

1. If `session_id` is omitted, the API creates a new chat session and returns its UUID.
2. If an existing `session_id` is supplied, the API reuses that session and updates `last_seen_at`.
3. If a valid UUID does not match an existing session, the API returns HTTP 404.
4. If `session_id` is not a valid UUID, the API returns HTTP 422.

**Create a new session**

```bash
curl -i -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"I need a plumber in Vijayawada"}'
```

**Reuse an existing session**

Replace the example UUID with the `session_id` returned by the first response.

```bash
curl -i -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"What is the estimated price?","session_id":"550e8400-e29b-41d4-a716-446655440000"}'
```

### Success response — HTTP 200

```json
{
  "reply": "Got it. Looking for a plumber in Vijayawada (flexible).",
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "language": "en",
  "request": {
    "service": "plumber",
    "problem": "I need a plumber in Vijayawada",
    "urgency": "flexible",
    "city": "Vijayawada",
    "area": null,
    "time_window": null
  },
  "safety_steps": [],
  "price_range": [200, 600]
}
```

The UUID above is illustrative. The API generates the actual session UUID.

### Validation error — HTTP 422

Request:

```bash
curl -i -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message":""}'
```

Response:

```json
{
  "detail": [
    {
      "type": "string_too_short",
      "loc": ["body", "message"],
      "msg": "String should have at least 1 character",
      "input": "",
      "ctx": {
        "min_length": 1
      }
    }
  ]
}
```

### Unknown session — HTTP 404

Returned when a valid UUID does not match an existing chat session.

Request:

```bash
curl -i -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Need a plumber","session_id":"550e8400-e29b-41d4-a716-446655440000"}'
```

Response:

```json
{
  "detail": "Chat session not found"
}
```

### Invalid session UUID — HTTP 422

Returned when the supplied `session_id` is not a valid UUID.

The response follows FastAPI's standard request validation error format.

## 3. POST /api/v1/voice

Accepts an audio file using multipart form data. The upload limit is configured by
`MAX_AUDIO_MB` (default 10 MB). Accepted content types start with `audio/`; `video/webm` is also
accepted for browser microphone recordings.

**Request**

```bash
curl -i -X POST http://localhost:8000/api/v1/voice \
  -F "file=@audio.wav;type=audio/wav"
```

**Request fields**

| Field | Type | Required | Description |
|---|---|---|---|
| file | audio file | Yes | Audio recording to transcribe |
| session_id | UUID | No | Existing chat session identifier |

### Voice session support

The `/voice` endpoint follows the same session behavior as `/chat`.

1. If `session_id` is omitted, the API creates a session and returns its UUID.
2. If an existing `session_id` is supplied, the API reuses that session and updates `last_seen_at`.
3. If a valid UUID does not match an existing session, the API returns HTTP 404.
4. If `session_id` is not a valid UUID, the API returns HTTP 422.

Session reuse preserves the session identifier and database record.
The current agent graph processes each transcript independently and
does not yet retain conversational context across voice turns.

To reuse a session, include its UUID as another multipart form field:

```bash
curl -i -X POST http://localhost:8000/api/v1/voice \
  -F "file=@audio.wav;type=audio/wav" \
  -F "session_id=550e8400-e29b-41d4-a716-446655440000"
```

**Success response — HTTP 200**

Example response:

```json
{
  "reply": "Got it. Looking for a plumber in Vijayawada (flexible).",
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "language": "en",
  "request": {
    "service": "plumber",
    "problem": "I need a plumber in Vijayawada",
    "urgency": "flexible",
    "city": "Vijayawada",
    "area": null,
    "time_window": null
  },
  "safety_steps": [],
  "price_range": [200, 600],
  "transcript": "I need a plumber in Vijayawada",
  "stt_provider": "groq-whisper",
  "stt_confidence": 0.92,
  "stt_language": "en",
  "reply_audio_base64": null,
  "timings_ms": {
    "stt": 350.0,
    "agent": 500.0,
    "tts": 200.0,
    "total": 1050.0
  }
}
```

The values above are illustrative. The API generates the session UUID when `session_id` is omitted.

**STT response fields**

| Field | Type | Description |
|---|---|---|
| stt_confidence | number or null | STT confidence score between 0 and 1. Null when unavailable. |
| stt_language | string or null | Normalized lowercase two-letter language code returned by either STT provider (e.g., en, hi, te). Null when missing or unrecognized. |

The `stt_language` field represents the normalized language detected by the speech-to-text provider and may differ from the agent's `language` field. Both Groq Whisper and faster-whisper return a consistent lowercase two-letter language code. Telugu, Hindi, and English are normalized to `te`, `hi`, and `en` respectively. Other two-letter ASCII language codes are preserved. Missing or unrecognized language names return `null`.

**Empty audio error — HTTP 400**

Request:

```bash
curl -i -X POST http://localhost:8000/api/v1/voice \
  -F "file=@empty-audio.wav;type=audio/wav"
```

Response:

```json
{
  "detail": "Empty audio file"
}
```

**File too large error — HTTP 413**

Request:

```bash
curl -i -X POST http://localhost:8000/api/v1/voice \
  -F "file=@large-audio.wav;type=audio/wav"
```

Response:

```json
{
  "detail": "Audio file too large"
}
```

**Unsupported file type — HTTP 415**

Returned when the uploaded file is not audio (except `video/webm`).

```json
{
  "detail": "Unsupported audio file type"
}
```

**Unknown session — HTTP 404**

Returned when a valid `session_id` does not match an existing chat session.

**Invalid session UUID — HTTP 422**

Returned when the supplied `session_id` is not a valid UUID. The response follows FastAPI's
standard request validation error format.

**No speech detected — HTTP 422**

Returned when the transcription provider returns an empty transcript.

```json
{
  "detail": "Could not hear anything. Try again."
}
```

**Speech-to-text unavailable — HTTP 503**

Returned when no speech-to-text provider is available, including when Groq
Whisper times out and local fallback is disabled.

Request:

```bash
curl -i -X POST http://localhost:8000/api/v1/voice -F "file=@test-audio.wav;type=audio/wav"
```

Response:

```json
{
  "detail": "No speech-to-text provider available. Set GROQ_API_KEY."
}
```

**Text-to-speech failure or timeout — HTTP 200**

If text-to-speech synthesis fails or times out, the API still returns
a successful response containing the transcript, session ID, language,
structured service request, and text reply.

The `reply_audio_base64` field is `null`.

Relevant response fields:

```json
{
  "reply": "Got it. Looking for a plumber in Vijayawada (flexible).",
  "reply_audio_base64": null
}
```

Clients should display the text reply even when audio is unavailable.

## 4. GET /api/v1/providers

Returns providers matching a service and city.

**Request**

```bash
curl -i "http://localhost:8000/api/v1/providers?service=plumber&city=Vijayawada"
```

Required query parameters:

- `service`: Service code, such as `plumber`.
- `city`: Supported city, such as `Vijayawada`.

Optional query parameter:

- `limit`: Number of results, default 5, maximum 50.

**Success response — HTTP 200**

Request:

```bash
curl -i "http://localhost:8000/api/v1/providers?service=plumber&city=Vijayawada"
```

Response:

```json
[
  {
    "id": 44,
    "name": "Ravi Rao",
    "service_code": "plumber",
    "city": "Vijayawada",
    "area": "Patamata",
    "rating": 4.1,
    "price_min": 200,
    "price_max": 600
  },
  {
    "id": 42,
    "name": "Gopi Naidu",
    "service_code": "plumber",
    "city": "Vijayawada",
    "area": "Patamata",
    "rating": 3.9,
    "price_min": 200,
    "price_max": 600
  },
  {
    "id": 41,
    "name": "Lakshmi Rao",
    "service_code": "plumber",
    "city": "Vijayawada",
    "area": "Patamata",
    "rating": 3.8,
    "price_min": 200,
    "price_max": 600
  },
  {
    "id": 43,
    "name": "Anil Rao",
    "service_code": "plumber",
    "city": "Vijayawada",
    "area": "Gunadala",
    "rating": 3.6,
    "price_min": 200,
    "price_max": 600
  }
]
```

This is the actual captured response after running the project seed script.

**Missing required parameter — HTTP 422**

Request:

```bash
curl -i "http://localhost:8000/api/v1/providers?city=Vijayawada"
```

Response:

```json
{
  "detail": [
    {
      "type": "missing",
      "loc": ["query", "service"],
      "msg": "Field required",
      "input": null
    }
  ]
}
```

**Limit exceeds maximum — HTTP 422**

Request:

```bash
curl -i "http://localhost:8000/api/v1/providers?service=plumber&city=Vijayawada&limit=100"
```

Response:

```json
{
  "detail": [
    {
      "type": "less_than_equal",
      "loc": ["query", "limit"],
      "msg": "Input should be less than or equal to 50",
      "input": "100",
      "ctx": {
        "le": 50
      }
    }
  ]
}
```

## 5. GET /api/v1/providers/{provider_id}/slots

Returns up to 20 future, unbooked slots for a provider, ordered by start time.

**Request**

```bash
curl -i http://localhost:8000/api/v1/providers/44/slots
```

**Success response — HTTP 200**

```json
[
  {
    "slot_id": 101,
    "starts_at": "2026-12-16T09:00:00Z",
    "ends_at": "2026-12-16T10:00:00Z"
  }
]
```

**Unknown provider — HTTP 404**

Returned when `provider_id` does not identify a provider.

## 6. POST /api/v1/bookings

Books a future slot for the specified provider. Booking the slot and marking it unavailable
happen atomically, so only one request can book a given slot.

**Request**

```bash
curl -i -X POST http://localhost:8000/api/v1/bookings \
  -H "Content-Type: application/json" \
  -d '{
    "provider_id": 44,
    "slot_id": 101,
    "service": "plumber",
    "city": "Vijayawada",
    "area": "Patamata",
    "problem": "Leaking kitchen tap",
    "urgency": "flexible",
    "session_id": "550e8400-e29b-41d4-a716-446655440000"
  }'
```

**Request fields**

| Field | Type | Required | Description |
|---|---|---|---|
| provider_id | integer | Yes | Provider who will perform the service |
| slot_id | integer | Yes | Future, unbooked slot belonging to the provider |
| service | string | Yes | Service code; must match the provider |
| city | string | Yes | Provider's city |
| area | string or null | No | Requested service area |
| problem | string | Yes | Description of the issue |
| urgency | string | Yes | `emergency`, `today`, or `flexible` |
| session_id | UUID | No | Existing chat session to associate with the booking |

When `session_id` is omitted, the API creates a session and a user linked to it. When a session
is supplied, its existing user is reused, or a user is created and linked if it does not yet
have one.

**Success response — HTTP 201**

```json
{
  "booking_id": 501,
  "status": "pending",
  "provider": {
    "id": 44,
    "name": "Ravi Rao",
    "service_code": "plumber",
    "city": "Vijayawada",
    "area": "Patamata",
    "rating": 4.1,
    "price_min": 200,
    "price_max": 600
  },
  "slot": {
    "slot_id": 101,
    "starts_at": "2026-12-16T09:00:00Z",
    "ends_at": "2026-12-16T10:00:00Z"
  }
}
```

**Conflict — HTTP 409**

Returned if the slot has already been booked or another request books it concurrently.

```json
{
  "detail": "Slot is already booked"
}
```

**Not found — HTTP 404**

Returned when the provider, slot, or supplied session does not exist.

**Invalid booking — HTTP 422**

Returned when the slot belongs to a different provider, is in the past, or the service/city
does not match the provider. Invalid request fields also return FastAPI's standard validation
error format.

## 7. POST /api/v1/bookings/{booking_id}/cancel

Cancels a pending or confirmed booking and makes its slot available again. Updating the
booking status and freeing the slot happen atomically.

**Request**

```bash
curl -i -X POST http://localhost:8000/api/v1/bookings/501/cancel
```

**Success response — HTTP 200**

The response contains the cancelled booking using the same shape as booking creation:

```json
{
  "booking_id": 501,
  "status": "cancelled",
  "provider": {
    "id": 44,
    "name": "Ravi Rao",
    "service_code": "plumber",
    "city": "Vijayawada",
    "area": "Patamata",
    "rating": 4.1,
    "price_min": 200,
    "price_max": 600
  },
  "slot": {
    "slot_id": 101,
    "starts_at": "2026-12-16T09:00:00Z",
    "ends_at": "2026-12-16T10:00:00Z"
  }
}
```

**Not found — HTTP 404**

Returned when `booking_id` does not identify a booking.

**Conflict — HTTP 409**

Returned when the booking is already cancelled or its status does not allow cancellation.

**Authentication — not yet**

The endpoint has no authentication: anyone who knows a `booking_id` can cancel that booking. This is a known gap until OTP login lands; the cancel endpoint must then check that the booking belongs to the caller.

After a cancellation the slot can be booked again. The database allows at most one booking per slot that is not cancelled (see `docs/adr/0003-partial-unique-index-for-bookings.md`).


## 8. POST /api/v1/image

Diagnoses a home-service problem from an uploaded photo.

### Request

```bash
curl -i -X POST http://localhost:8000/api/v1/image \
  -F "file=@photo.jpg" \
  -F "note=Water leaking from the pipe"
```

**Request fields**

| Field | Type | Required | Description |
|---|---|---|---|
| file | file | Yes | JPEG, PNG, or WebP image |
| note | string | No | Additional context, maximum 500 characters |

The default maximum image size is 5 MB, configurable using
`MAX_IMAGE_MB`.

### Success response — HTTP 200

```json
{
  "service": "plumber",
  "problem": "Leaking water pipe",
  "hazard": false,
  "confidence": 0.95
}
```

### Error responses

| Status | Description |
|---|---|
| 400 | Empty image or invalid multipart request |
| 413 | Image exceeds the configured size limit |
| 415 | Unsupported image MIME type |
| 422 | Request validation failed |
| 429 | Rate limit exceeded |
| 503 | Photo diagnosis unavailable |

### Privacy

Image uploads are processed in memory without writing them
to temporary disk storage.

The default rate limit is 5 requests per minute per IP,
configurable using `IMAGE_RATE_LIMIT`.

## Rate limiting

The public API endpoints have per-IP rate limits:

| Endpoint | Default limit |
|---|---|
| POST `/api/v1/chat` | 20 requests per minute |
| POST `/api/v1/voice` | 10 requests per minute |
| POST `/api/v1/image` | 5 requests per minute |
| GET `/api/v1/providers` | 60 requests per minute |
| GET `/api/v1/providers/{provider_id}/slots` | 60 requests per minute |
| POST `/api/v1/bookings` | 60 requests per minute |
| POST `/api/v1/bookings/{booking_id}/cancel` | 60 requests per minute |

These limits can be configured using the following environment variables:

- `CHAT_RATE_LIMIT`
- `VOICE_RATE_LIMIT`
- `IMAGE_RATE_LIMIT`
- `PROVIDERS_RATE_LIMIT` (provider search, slot listing, booking creation, and cancellation)

**Rate limit exceeded — HTTP 429**

When a client exceeds its allowed request limit, the API returns HTTP 429.

Example response:

```json
{
  "detail": "Rate limit exceeded"
}
```

## Telegram webhook

### POST `/telegram/webhook`

Receives Telegram bot updates and processes supported messages
through the existing Telegram message handler.

### Authentication

| Header | Type | Required |
|---|---|---|
| `X-Telegram-Bot-Api-Secret-Token` | string | Yes, when `TELEGRAM_WEBHOOK_SECRET` is configured |

The header is validated against `TELEGRAM_WEBHOOK_SECRET`
using a constant-time comparison.

| Environment | Secret configured | Header | HTTP status |
|---|---|---|---|
| Any | Yes | Correct | 200 |
| Any | Yes | Missing or incorrect | 403 |
| development | No | Not required | 200 |
| Any other environment | No | Any | 403 |

Unauthorized requests are rejected before the agent runs.

### Request body

A JSON object containing a Telegram update.

### Success response — HTTP 200

```json
{
  "ok": true
}
```

### Error responses

| Status | Description |
|---|---|
| 403 | Missing or incorrect secret, or secret not configured outside development |
| 422 | Request validation failed |

Example HTTP 403 response:

```json
{
  "detail": "Forbidden"
}
```

### Long polling compatibility

Long polling invokes the Telegram message handler directly
and does not require the HTTP authentication header.

## Planned endpoints

| Method | Path | Owner |
|---|---|---|
| POST | `/api/v1/auth/otp/request`, `/verify` | Pair 3 |
| GET, PATCH | `/api/v1/bookings/{id}` | Pair 3 |
| GET | `/api/v1/users/me/bookings` | Pair 3 |
| GET, POST, PATCH | `/api/v1/admin/providers` | Pair 3 |
| GET | `/api/v1/admin/metrics`, `/admin/tickets` | Pair 3 |

## API development rule

Change `backend/app/schemas/api.py` and `frontend/src/api/types.ts` in the same PR.

The exported OpenAPI specification should be updated whenever the API contract changes.
