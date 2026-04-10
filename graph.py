"""
LangGraph State Machine Definition

Flow:
  START
    → load_data
    → [parallel] data_analyst_node + pm_agent_node
    → orchestrator_node  (conditional edge)
        ├── "marketing"  → marketing_agent_node → orchestrator_node
        ├── "critic"     → risk_critic_node     → orchestrator_node
        ├── "analyst"    → data_analyst_node    → orchestrator_node
        └── "synthesize" → synthesize_node
    → END
"""

import logging
from langgraph.graph import StateGraph, END

from state import WarRoomState
from agents import (
    data_analyst_node,
    pm_agent_node,
    marketing_agent_node,
    risk_critic_node,
    orchestrator_node,
    synthesize_node,
)
from agents.orchestrator import route_after_orchestrator

logger = logging.getLogger("war_room.graph")


def load_data_node(state: WarRoomState) -> WarRoomState:
    """Initialises paths and default values in state."""
    logger.info("=== LOAD DATA NODE ===")
    logger.info("[Graph] Paths: metrics=%s feedback=%s notes=%s",
                state["metrics_csv_path"],
                state["feedback_json_path"],
                state["release_notes_path"])
    return {
        **state,
        "iteration_count": 0,
        "routing_decision": None,
        "metrics_analysis": None,
        "anomalies": None,
        "trend_comparison": None,
        "sentiment_result": None,
        "analyst_report": None,
        "pm_report": None,
        "marketing_report": None,
        "critic_report": None,
        "final_decision": None,
    }


def build_graph() -> StateGraph:
    graph = StateGraph(WarRoomState)

    # --- Nodes ---
    graph.add_node("load_data", load_data_node)
    graph.add_node("data_analyst", data_analyst_node)
    graph.add_node("pm_agent", pm_agent_node)
    graph.add_node("orchestrator", orchestrator_node)
    graph.add_node("marketing", marketing_agent_node)
    graph.add_node("critic", risk_critic_node)
    graph.add_node("synthesize", synthesize_node)

    # --- Entry point ---
    graph.set_entry_point("load_data")

    # --- Phase 1: load → parallel analyst + PM ---
    # LangGraph doesn't natively fan-out to parallel nodes in the same way as async,
    # so we run analyst first, then pm sequentially (both happen before orchestrator).
    # For true parallelism you'd use asyncio — kept sequential here for clarity/reliability.
    graph.add_edge("load_data", "data_analyst")
    graph.add_edge("data_analyst", "pm_agent")

    # --- Phase 2: PM → orchestrator (conditional routing) ---
    graph.add_edge("pm_agent", "orchestrator")

    graph.add_conditional_edges(
        "orchestrator",
        route_after_orchestrator,
        {
            "marketing": "marketing",
            "critic": "critic",
            "analyst": "data_analyst",
            "synthesize": "synthesize",
        },
    )

    # --- After marketing/critic → back to orchestrator ---
    graph.add_edge("marketing", "orchestrator")
    graph.add_edge("critic", "orchestrator")

    # --- Synthesize → END ---
    graph.add_edge("synthesize", END)

    logger.info("[Graph] Graph compiled successfully")
    return graph.compile()
