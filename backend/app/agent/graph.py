"""The LangGraph agent.

Greetings and thanks go directly to response generation.
Service requests and other messages go through extraction and safety checks.
"""

from functools import lru_cache
from typing import Any, Literal, cast
from uuid import UUID, uuid4

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.agent.nodes.extract import Extractor, extract_details_node
from app.agent.nodes.intent import classify_intent_node
from app.agent.nodes.language import detect_language_node
from app.agent.nodes.respond import respond_node
from app.agent.nodes.safety import safety_check_node
from app.agent.state import AgentState
from app.core.config import get_settings
from app.llm.router import make_structured_extractor


def route_after_intent(
    state: AgentState,
) -> Literal["respond", "extract_details"]:
    """Choose the next node based on the classified intent."""
    if state.get("intent") in ("greeting", "thanks"):
        return "respond"

    return "extract_details"


def build_graph(
    extractor: Extractor | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
) -> CompiledStateGraph:
    """Build and compile the agent graph."""

    def extract(state: AgentState) -> AgentState:
        return extract_details_node(state, extractor)

    graph = StateGraph(AgentState)
    graph.add_node("detect_language", detect_language_node)
    graph.add_node("classify_intent", classify_intent_node)
    graph.add_node("extract_details", extract)
    graph.add_node("safety_check", safety_check_node)
    graph.add_node("respond", respond_node)

    graph.add_edge(START, "detect_language")
    graph.add_edge("detect_language", "classify_intent")

    graph.add_conditional_edges(
        "classify_intent",
        route_after_intent,
        {
            "respond": "respond",
            "extract_details": "extract_details",
        },
    )

    graph.add_edge("extract_details", "safety_check")
    graph.add_edge("safety_check", "respond")
    graph.add_edge("respond", END)

    return graph.compile(checkpointer=checkpointer)


@lru_cache
def get_agent() -> CompiledStateGraph:
    """Create the agent with a persistent checkpointer."""
    settings = get_settings()
    database_url = settings.database_url

    checkpointer: BaseCheckpointSaver

    if database_url.startswith(("postgresql://", "postgresql+psycopg://")):
        from langgraph.checkpoint.postgres import PostgresSaver

        connection_string = database_url.replace(
            "postgresql+psycopg://",
            "postgresql://",
            1,
        )

        pool: ConnectionPool[Connection[dict[str, Any]]] = ConnectionPool(
            conninfo=connection_string,
            min_size=1,
            max_size=10,
            kwargs={
                "autocommit": True,
                "prepare_threshold": 0,
                "row_factory": dict_row,
            },
            open=False,
        )
        pool.open(wait=True)

        checkpointer = PostgresSaver(pool)
        checkpointer.setup()
    else:
        checkpointer = MemorySaver()

    return build_graph(
        extractor=make_structured_extractor(),
        checkpointer=checkpointer,
    )


def run_agent(
    message: str,
    session_id: UUID | None = None,
) -> AgentState:
    """Run the agent in the supplied chat session."""
    thread_id = str(session_id) if session_id is not None else str(uuid4())

    return cast(
        AgentState,
        get_agent().invoke(
            {"message": message},
            config={"configurable": {"thread_id": thread_id}},
        ),
    )
