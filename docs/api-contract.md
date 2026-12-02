# API Contract

The backend is the source of truth. FastAPI generates the OpenAPI specification automatically.

- Interactive documentation: http://localhost:8000/docs
- Raw OpenAPI specification: http://localhost:8000/openapi.json
- Exported specification: `docs/openapi.json`

Export the specification after API changes:

```bash
curl http://localhost:8000/openapi.json -o docs/openapi.json
```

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

**Request**

```bash
curl -i -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"I need a plumber in Vijayawada"}'
```

**Success response — HTTP 200**

```json
{
  "reply": "Got it. Looking for a plumber in Vijayawada (flexible).",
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

**Validation error — HTTP 422**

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

### Planned: Chat session support

The `session_id` field is present in the request schema. Multi-turn conversation support using this ID is planned and is not documented as completed functionality.

**Planned request sketch**

```json
{
  "message": "I need a plumber in Vijayawada",
  "session_id": "session-123"
}
```

**Planned response sketch**

The response is expected to retain the existing ChatOut structure. The example below is illustrative, not a captured response.

```json
{
  "reply": "Got it. Looking for a plumber in Vijayawada (flexible).",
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

## 3. POST /api/v1/voice

Accepts an audio file using multipart form data. The upload limit is 10 MB.

**Request**

```bash
curl -i -X POST http://localhost:8000/api/v1/voice \
  -F "file=@audio.wav;type=audio/wav"
```

**Success response — HTTP 200**

Not captured. Requires a valid speech recording and an available speech-to-text provider.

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

**No speech detected — HTTP 422**

Expected when the transcription provider returns no transcript. Actual response not captured.

```json
{
  "detail": "Could not hear anything. Try again."
}
```

**Speech-to-text unavailable — HTTP 503**

Returned when no speech-to-text provider is available.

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
## Rate limiting

The public API endpoints have per-IP rate limits:

| Endpoint | Default limit |
|---|---|
| POST `/api/v1/chat` | 20 requests per minute |
| POST `/api/v1/voice` | 10 requests per minute |
| GET `/api/v1/providers` | 60 requests per minute |

These limits can be configured using the following environment variables:

- `CHAT_RATE_LIMIT`
- `VOICE_RATE_LIMIT`
- `PROVIDERS_RATE_LIMIT`

**Rate limit exceeded — HTTP 429**

When a client exceeds its allowed request limit, the API returns HTTP 429.

Example response:

```json
{
  "detail": "Rate limit exceeded"
}
```

## Other endpoints

| Method | Path | Status |
|---|---|---|
| POST | `/telegram/webhook` | Stub (week 6) |

## Planned endpoints

| Method | Path | Owner |
|---|---|---|
| POST | `/api/v1/auth/otp/request`, `/verify` | Pair 3 |
| POST | `/api/v1/image` | Pair 1 |
| GET, PATCH | `/api/v1/bookings/{id}` | Pair 3 |
| GET | `/api/v1/users/me/bookings` | Pair 3 |
| GET, POST, PATCH | `/api/v1/admin/providers` | Pair 3 |
| GET | `/api/v1/admin/metrics`, `/admin/tickets` | Pair 3 |

## API development rule

Change `backend/app/schemas/api.py` and `frontend/src/api/types.ts` in the same PR.

The exported OpenAPI specification should be updated whenever the API contract changes.
