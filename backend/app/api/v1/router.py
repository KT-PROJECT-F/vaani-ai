from fastapi import APIRouter

from app.api.v1 import bookings, chat, image, providers, voice

api_router = APIRouter()
api_router.include_router(chat.router, tags=["chat"])
api_router.include_router(voice.router, tags=["voice"])
api_router.include_router(image.router, tags=["image"])
api_router.include_router(providers.router, tags=["providers"])
api_router.include_router(bookings.router, tags=["bookings"])

# TODO (Pair 3): auth.py (mock OTP), admin.py
