"""The LangGraph agent.

Greetings and thanks go directly to response generation.
Service requests and other messages go through extraction, safety checks,
provider search, and response generation.
"""

import logging
from functools import lru_cache
from typing import Any, Literal, cast
from uuid import UUID

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.agent.nodes.booking import BookingLookup, booking_status_node
from app.agent.nodes.extract import Extractor, extract_details_node
from app.agent.nodes.intent import classify_intent_node
from app.agent.nodes.language import detect_language_node
from app.agent.nodes.manage import detect_booking_action
from app.agent.nodes.respond import respond_node
from app.agent.nodes.safety import safety_check_node
from app.agent.nodes.search import ProviderSearcher, find_providers_node
from app.agent.schemas import ServiceRequest
from app.agent.state import AgentState
from app.core.config import get_settings
from app.llm.router import make_structured_extractor
from app.llm.tracing import tracing_context

logger = logging.getLogger(__name__)

POSTGRES_CONNECT_TIMEOUT = 2.0


def reset_turn_state(state: AgentState) -> AgentState:
    """Clear only values that belong to the previous message."""
    return {
        "intent": "other",
        "safety_steps": [],
        "providers": [],
        "provider_search_status": None,
        "reply": "",
    }


def merge_service_requests(
    previous: ServiceRequest,
    current: ServiceRequest,
) -> ServiceRequest:
    """Merge new details while keeping urgency scoped to the active service."""
    is_new_service = current.service != "unknown" and current.service != previous.service

    if is_new_service or current.urgency != "flexible":
        urgency = current.urgency
    else:
        urgency = previous.urgency

    return ServiceRequest(
        service=(current.service if current.service != "unknown" else previous.service),
        problem=(
            current.problem
            if current.service != "unknown" and current.problem
            else previous.problem
        ),
        urgency=urgency,
        city=current.city or previous.city,
        area=current.area or previous.area,
        time_window=current.time_window or previous.time_window,
    )


def route_after_intent(
    state: AgentState,
) -> Literal["respond", "extract_details", "booking_status"]:
    """Choose the next node based on intent and booking-management action."""
    if detect_booking_action(state.get("message", "")) == "status":
        return "booking_status"

    if state.get("intent") in ("greeting", "thanks"):
        return "respond"

    # Service requests and other messages use the normal service flow.
    return "extract_details"


def build_graph(
    extractor: Extractor | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
    provider_searcher: ProviderSearcher | None = None,
    booking_lookup: BookingLookup | None = None,
) -> CompiledStateGraph:
    """Build and compile the agent graph."""

    def extract(state: AgentState) -> AgentState:
        result = extract_details_node(state, extractor)
        previous_request = state.get("request") or ServiceRequest(
            service="unknown",
            problem="",
            urgency="flexible",
            city=None,
            area=None,
            time_window=None,
        )
        current_request = result["request"]

        return {
            "request": merge_service_requests(
                previous_request,
                current_request,
            )
        }

    graph = StateGraph(AgentState)
    graph.add_node("reset_turn", reset_turn_state)
    graph.add_node("detect_language", detect_language_node)
    graph.add_node("classify_intent", classify_intent_node)
    graph.add_node("extract_details", extract)
    graph.add_node("safety_check", safety_check_node)
    graph.add_node(
        "find_providers",
        lambda state: find_providers_node(state, provider_searcher),
    )
    graph.add_node("respond", respond_node)
    graph.add_node(
        "booking_status",
        lambda state: booking_status_node(state, booking_lookup),
    )

    graph.add_edge(START, "reset_turn")
    graph.add_edge("reset_turn", "detect_language")
    graph.add_edge("detect_language", "classify_intent")

    graph.add_conditional_edges(
        "classify_intent",
        route_after_intent,
        {
            "respond": "respond",
            "extract_details": "extract_details",
            "booking_status": "booking_status",
        },
    )

    graph.add_edge("extract_details", "safety_check")
    graph.add_edge("safety_check", "find_providers")
    graph.add_edge("find_providers", "respond")
    graph.add_edge("respond", END)
    graph.add_edge("booking_status", END)

    # Checkpointing is optional for stateless calls and tests.
    return graph.compile(checkpointer=checkpointer)


@lru_cache
def get_stateless_agent() -> CompiledStateGraph:
    """Create an agent that does not save conversation checkpoints."""
    return build_graph(extractor=make_structured_extractor())


@lru_cache
def get_agent() -> CompiledStateGraph:
    """Create the session agent with a persistent checkpointer when available."""
    settings = get_settings()
    database_url = settings.database_url

    checkpointer: BaseCheckpointSaver = MemorySaver()

    if database_url.startswith(("postgresql://", "postgresql+psycopg://")):
        from langgraph.checkpoint.postgres import PostgresSaver

        connection_string = database_url.replace(
            "postgresql+psycopg://",
            "postgresql://",
            1,
        )

        pool: ConnectionPool[Connection[dict[str, Any]]] | None = None

        try:
            pool = ConnectionPool(
                conninfo=connection_string,
                min_size=1,
                max_size=10,
                timeout=POSTGRES_CONNECT_TIMEOUT,
                kwargs={
                    "autocommit": True,
                    "prepare_threshold": 0,
                    "row_factory": dict_row,
                },
                open=False,
            )
            pool.open(wait=True, timeout=POSTGRES_CONNECT_TIMEOUT)

            postgres_checkpointer = PostgresSaver(pool)
            postgres_checkpointer.setup()
            checkpointer = postgres_checkpointer

        except Exception:
            logger.exception(
                "PostgreSQL checkpointer initialization failed; "
                "using in-memory checkpointing instead"
            )
            if pool is not None:
                pool.close()

    return build_graph(
        extractor=make_structured_extractor(),
        checkpointer=checkpointer,
    )


def run_agent(
    message: str,
    session_id: UUID | None = None,
) -> AgentState:
    """Run a message with optional session persistence and tracing."""
    config: RunnableConfig = {}

    if session_id is not None:
        config["configurable"] = {"thread_id": str(session_id)}

    with tracing_context(session_id) as callbacks:
        if callbacks:
            config["callbacks"] = callbacks

        if session_id is None:
            result = get_stateless_agent().invoke(
                {"message": message, "session_id": session_id},
                config=config or None,
            )
        else:
            result = get_agent().invoke(
                {"message": message, "session_id": session_id},
                config=config,
            )

    return cast(AgentState, result)
