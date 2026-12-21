"""The structured output the agent extracts from every request."""

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.cities import SUPPORTED_CITIES

ServiceType = Literal[
    "plumber",
    "electrician",
    "water_tanker",
    "ac_repair",
    "carpenter",
    "house_cleaning",
    "pest_control",
    "appliance_repair",
    "ro_service",
    "painter",
    "unknown",
]

Urgency = Literal["emergency", "today", "flexible"]

Language = Literal["en", "te", "hi", "mixed"]


class ServiceRequest(BaseModel):
    service: ServiceType = Field("unknown", description="Which home service is needed")
    problem: str = Field("", description="Short English summary of the problem")
    urgency: Urgency = Field("flexible", description="emergency, today or flexible")
    city: str | None = Field(None, description=f"One of {SUPPORTED_CITIES}, or null")
    area: str | None = Field(None, description="Locality or landmark inside the city")
    time_window: str | None = Field(
        None, description="morning, afternoon, evening, now, or a specific time"
    )


class PhotoDiagnosis(BaseModel):
    """Structured diagnosis extracted from a home-service photo."""

    service: ServiceType = Field(description="The home service required to fix the visible problem")
    problem: str = Field(description="A short English summary of the visible problem")
    hazard: bool = Field(description="Whether the image shows a safety hazard")
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence in the diagnosis, from 0 to 1",
    )
