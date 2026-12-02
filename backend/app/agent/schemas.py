"""The structured output the agent extracts from every request."""

import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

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

SUPPORTED_CITIES = [
    "Hyderabad",
    "Vijayawada",
    "Guntur",
    "Visakhapatnam",
    "Tirupati",
]

# Common LLM variations mapped to the exact supported service values.
SERVICE_ALIASES = {
    "water tanker": "water_tanker",
    "water delivery": "water_tanker",
    "tanker service": "water_tanker",
    "ac repair": "ac_repair",
    "air conditioner repair": "ac_repair",
    "air conditioning": "ac_repair",
    "pest control": "pest_control",
    "pest removal": "pest_control",
    "appliance repair": "appliance_repair",
    "washing machine repair": "appliance_repair",
    "fridge repair": "appliance_repair",
    "ro service": "ro_service",
    "ro purifier service": "ro_service",
    "water purifier service": "ro_service",
    "house cleaning": "house_cleaning",
    "home cleaning": "house_cleaning",
    "cleaning": "house_cleaning",
    "painting": "painter",
    "wall painting": "painter",
}

VALID_SERVICES = {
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
}


class ServiceRequest(BaseModel):
    service: ServiceType = Field(
        "unknown",
        description=(
            "Return exactly one canonical service value: "
            "plumber, electrician, water_tanker, ac_repair, carpenter, "
            "house_cleaning, pest_control, appliance_repair, ro_service, "
            "painter, or unknown. Use underscores, not spaces."
        ),
    )

    problem: str = Field(
        "",
        description="Short English summary of the problem",
    )

    urgency: Urgency = Field(
        "flexible",
        description="emergency, today or flexible",
    )

    city: str | None = Field(
        None,
        description=f"One of {SUPPORTED_CITIES}, or null",
    )

    area: str | None = Field(
        None,
        description="Locality or landmark inside the city",
    )

    time_window: str | None = Field(
        None,
        description="morning, afternoon, evening, now, or a specific time",
    )

    @field_validator("service", mode="before")
    @classmethod
    def normalize_service(cls, value: Any) -> Any:
        """Normalize common LLM service-name variations before validation."""

        if not isinstance(value, str):
            return value

        normalized = value.strip().lower()
        normalized = re.sub(r"[_-]+", " ", normalized)
        normalized = re.sub(r"\s+", " ", normalized)

        if normalized in SERVICE_ALIASES:
            return SERVICE_ALIASES[normalized]

        canonical = normalized.replace(" ", "_")

        if canonical in VALID_SERVICES:
            return canonical

        # Do not guess a service from vague labels such as
        # "repair", "technician", or "service".
        return "unknown"

    def missing_fields(self) -> list[str]:
        missing: list[str] = []

        if self.service == "unknown":
            missing.append("service")

        if not self.city:
            missing.append("city")

        return missing
