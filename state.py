"""
Shared LangGraph state schema for the War Room multi-agent system.
Every agent reads from and writes to this TypedDict.
"""

from typing import TypedDict, Optional


class WarRoomState(TypedDict):
    # --- Raw inputs (loaded once at start) ---
    metrics_csv_path: str
    feedback_json_path: str
    release_notes_path: str

    # --- Tool outputs (populated by agents) ---
    metrics_analysis: Optional[dict]       # from analyze_metrics()
    anomalies: Optional[list]              # from detect_anomalies()
    trend_comparison: Optional[dict]       # from trend_comparison()
    sentiment_result: Optional[dict]       # from sentiment_summary()

    # --- Agent outputs ---
    analyst_report: Optional[str]
    pm_report: Optional[str]
    marketing_report: Optional[str]
    critic_report: Optional[str]

    # --- Orchestrator routing state ---
    routing_decision: Optional[str]        # e.g. "marketing", "analyst", "critic", "synthesize"
    iteration_count: int                   # tracks re-analysis loops (capped at 2)

    # --- Final output ---
    final_decision: Optional[dict]         # structured JSON decision
