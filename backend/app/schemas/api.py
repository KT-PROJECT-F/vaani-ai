"""Request and response models for the public API. Frontend types mirror these."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.agent.schemas import Language, PhotoDiagnosis, ServiceRequest, Urgency


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: UUID | None = None


class ChatOut(BaseModel):
    reply: str
    session_id: UUID | None = None
    language: Language
    request: ServiceRequest
    safety_steps: list[str] = []
    price_range: tuple[int, int] | None = None


class VoiceOut(ChatOut):
    transcript: str
    stt_provider: str
    stt_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    stt_language: str | None = None
    reply_audio_base64: str | None = None
    timings_ms: dict[str, float] | None = None


class ImageOut(PhotoDiagnosis):
    """Response from the photo diagnosis endpoint."""


class ProviderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    service_code: str
    city: str
    area: str
    rating: float
    price_min: int
    price_max: int


class ProviderSlotOut(BaseModel):
    slot_id: int
    starts_at: datetime
    ends_at: datetime


class BookingIn(BaseModel):
    provider_id: int = Field(gt=0)
    slot_id: int = Field(gt=0)
    service: str = Field(min_length=1, max_length=40)
    city: str = Field(min_length=1, max_length=60)
    area: str | None = Field(default=None, max_length=120)
    problem: str = Field(min_length=1, max_length=2000)
    urgency: Urgency
    session_id: UUID | None = None


class BookingOut(BaseModel):
    booking_id: int
    status: str
    provider: ProviderOut
    slot: ProviderSlotOut
