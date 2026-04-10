"""
Data Analyst Agent Node

Responsibilities:
- Load metrics CSV
- Call analyze_metrics(), detect_anomalies(), trend_comparison() tools
- Use LLM to produce a written metric summary with trends, anomalies, and alerts
"""

import os
import json
import logging
import pandas as pd
from tenacity import retry, stop_after_attempt, wait_exponential

from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

from state import WarRoomState
from tools import analyze_metrics, detect_anomalies, trend_comparison

logger = logging.getLogger("war_room.agents.data_analyst")

SYSTEM_PROMPT = """You are the Data Analyst in a cross-functional product war room.
Your role is to provide a rigorous, quantitative assessment of launch metrics.
Be precise, reference specific numbers, flag anomalies, and state your confidence level.
Avoid vague language. If a metric is alarming, say so directly."""


def _get_llm():
    return ChatGroq(
        model="llama-3.3-70b-versatile",
        temperature=0.1,
        api_key=os.environ["GROQ_API_KEY"],
    )


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def data_analyst_node(state: WarRoomState) -> WarRoomState:
    logger.info("=== DATA ANALYST AGENT STARTING ===")

    # Load data
    df = pd.read_csv(state["metrics_csv_path"])
    logger.info("[Analyst] Loaded metrics CSV: %d rows, %d columns", len(df), len(df.columns))

    # --- Tool calls ---
    logger.info("[Analyst] Calling tool: analyze_metrics()")
    metrics_analysis = analyze_metrics(df)

    logger.info("[Analyst] Calling tool: detect_anomalies()")
    anomalies = detect_anomalies(df)

    logger.info("[Analyst] Calling tool: trend_comparison()")
    trends = trend_comparison(df, launch_day="2024-03-04")

    # Summarise for LLM (keep tokens lean)
    anomaly_summary = f"{len(anomalies)} anomalies detected"
    high_anomalies = [a for a in anomalies if a["severity"] == "high"]
    anomaly_detail = json.dumps(high_anomalies[:10], indent=2)

    metric_changes = {
        k: f"{v['direction']} {abs(v['pct_change'])}%"
        for k, v in trends["comparisons"].items()
    }

    user_prompt = f"""You are analysing metrics for the PurpleMerit Smart Recommendations launch.

METRIC TRENDS (pre vs post launch):
{json.dumps(metric_changes, indent=2)}

HIGH-SEVERITY ANOMALIES ({len(high_anomalies)} total):
{anomaly_detail}

Total anomaly alerts: {anomaly_summary}

Key last-day values:
- Crash rate: {metrics_analysis['metrics'].get('crash_rate_pct', {}).get('last_value', 'N/A')}%
- API latency p95: {metrics_analysis['metrics'].get('api_latency_p95_ms', {}).get('last_value', 'N/A')}ms
- Support tickets: {metrics_analysis['metrics'].get('support_tickets', {}).get('last_value', 'N/A')}
- D1 Retention: {metrics_analysis['metrics'].get('d1_retention_pct', {}).get('last_value', 'N/A')}%
- D7 Retention: {metrics_analysis['metrics'].get('d7_retention_pct', {}).get('last_value', 'N/A')}%
- Payment success: {metrics_analysis['metrics'].get('payment_success_rate_pct', {}).get('last_value', 'N/A')}%

Write a concise analyst report (200-250 words) covering:
1. Which metrics are healthy vs concerning vs alarming
2. The most critical anomalies
3. Whether the data pattern suggests a quality/stability issue
4. Your overall data-driven assessment (Proceed / Pause / Roll Back) with reasoning
"""

    llm = _get_llm()
    response = llm.invoke([
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=user_prompt),
    ])

    analyst_report = response.content.strip()
    logger.info("[Analyst] Report generated (%d chars)", len(analyst_report))
    logger.info("[Analyst] Report preview: %s...", analyst_report[:200])

    return {
        **state,
        "metrics_analysis": metrics_analysis,
        "anomalies": anomalies,
        "trend_comparison": trends,
        "analyst_report": analyst_report,
    }
