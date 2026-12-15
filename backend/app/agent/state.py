from typing import Literal, TypedDict

from app.agent.schemas import Language, ServiceRequest

Intent = Literal["service_request", "greeting", "thanks", "other"]


class AgentState(TypedDict, total=False):
    message: str
    language: Language
    intent: Intent
    request: ServiceRequest
    safety_steps: list[str]
    reply: str
