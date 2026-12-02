from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from app.api.ratelimit import limiter
from app.api.v1.router import api_router
from app.channels.telegram import router as telegram_router
from app.core.config import get_settings
from app.core.logging import setup_logging

setup_logging()
settings = get_settings()


def rate_limit_exceeded_handler(request: Request, exc: Exception) -> JSONResponse:
    response = JSONResponse(
        content={"detail": "Rate limit exceeded"},
        status_code=429,
    )
    return request.app.state.limiter._inject_headers(response, request.state.view_rate_limit)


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
)

app.include_router(api_router, prefix="/api/v1")
app.include_router(telegram_router)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok", "env": settings.app_env}
