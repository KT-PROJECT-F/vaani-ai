from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler as slowapi_rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.middleware import RequestIdMiddleware
from app.api.ratelimit import limiter
from app.api.v1.router import api_router
from app.channels.telegram import router as telegram_router
from app.core.config import get_settings
from app.core.logging import setup_logging

setup_logging()
settings = get_settings()


def rate_limit_exceeded_handler(request: Request, exc: Exception) -> Response:
    if not isinstance(exc, RateLimitExceeded):
        raise exc
    slowapi_response = slowapi_rate_limit_exceeded_handler(request, exc)
    headers = {
        name: value
        for name, value in slowapi_response.headers.items()
        if name.lower() not in {"content-length", "content-type"}
    }
    return JSONResponse(
        {"detail": "Rate limit exceeded"},
        status_code=429,
        headers=headers,
    )


app = FastAPI(
    title="Vaani AI",
    version="0.1.0",
    description="Speak a service request in Telugu, English, Hindi or a mix.",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)

app.add_middleware(RequestIdMiddleware)
app.include_router(api_router, prefix="/api/v1")
app.include_router(telegram_router)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok", "env": settings.app_env}
