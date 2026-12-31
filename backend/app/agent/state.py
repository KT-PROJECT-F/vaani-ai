from typing import Literal, TypedDict
from uuid import UUID

from app.agent.schemas import Language, ServiceRequest

Intent = Literal["service_request", "greeting", "thanks", "other"]
ProviderSearchStatus = Literal["found", "not_found", "error"]


class ProviderResult(TypedDict):
    name: str
    area: str
    rating: float
    price_min: int
    price_max: int


class AgentState(TypedDict, total=False):
    message: str
    session_id: UUID | None
    language: Language
    intent: Intent
    request: ServiceRequest
    safety_steps: list[str]
    providers: list[ProviderResult]
    provider_search_status: ProviderSearchStatus | None
    reply: str
