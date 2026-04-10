"""
Product Manager Agent Node

Responsibilities:
- Load user feedback + release notes
- Call sentiment_summary() tool
- Evaluate success criteria from release notes
- Produce user impact assessment and initial go/no-go framing
"""

import os
import json
import logging
from tenacity import retry, stop_after_attempt, wait_exponential

from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

from state import WarRoomState
from tools import sentiment_summary

logger = logging.getLogger("war_room.agents.pm")

SYSTEM_PROMPT = """You are the Product Manager in a cross-functional product war room.
Your role is to assess user impact, evaluate whether success criteria are being met,
and frame the initial go/no-go recommendation from a product perspective.
Be user-centric, data-informed, and decisive."""


def _get_llm():
    return ChatGroq(
        model="llama-3.3-70b-versatile",
        temperature=0.2,
        api_key=os.environ["GROQ_API_KEY"],
    )


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def pm_agent_node(state: WarRoomState) -> WarRoomState:
    logger.info("=== PM AGENT STARTING ===")

    # Load feedback
    with open(state["feedback_json_path"], "r") as f:
        feedback_list = json.load(f)
    logger.info("[PM] Loaded %d feedback entries", len(feedback_list))

    # Load release notes
    with open(state["release_notes_path"], "r") as f:
        release_notes = f.read()
    logger.info("[PM] Loaded release notes (%d chars)", len(release_notes))

    # --- Tool call ---
    logger.info("[PM] Calling tool: sentiment_summary()")
    sentiment_result = sentiment_summary(feedback_list)

    s = sentiment_result["summary"]
    top_themes = ", ".join(s["top_themes"])

    user_prompt = f"""You are the PM reviewing the PurpleMerit Smart Recommendations launch.

SENTIMENT ANALYSIS RESULTS:
- Total feedback entries: {s['total_entries']}
- Positive: {s['positive_count']} ({s['positive_pct']}%)
- Negative: {s['negative_count']} ({s['negative_pct']}%)
- Neutral: {s['neutral_count']} ({s['neutral_pct']}%)
- Overall sentiment: {s['overall_sentiment']}
- Top themes: {top_themes}
- Representative negative quote: "{s['representative_quotes']['negative']}"
- Representative positive quote: "{s['representative_quotes']['positive']}"

SUCCESS CRITERIA (from release notes):
- D1 Retention ≥ 40% (actual: declining, ~35.8% on day 10)
- Crash rate < 1.5% (actual: ~2.4% — BREACHED)
- API latency p95 < 300ms (actual: ~421ms — BREACHED)
- Feature funnel completion ≥ 30% (actual: ~24.5% — BREACHED)
- Support tickets ≤ 120% baseline (actual: ~373% of baseline — BREACHED)

Write a concise PM report (200-250 words) covering:
1. User sentiment and top pain points
2. Which success criteria are met vs breached
3. User impact assessment — how many users are affected and how severely
4. Your product recommendation (Proceed / Pause / Roll Back) with clear reasoning
"""

    llm = _get_llm()
    response = llm.invoke([
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=user_prompt),
    ])

    pm_report = response.content.strip()
    logger.info("[PM] Report generated (%d chars)", len(pm_report))
    logger.info("[PM] Report preview: %s...", pm_report[:200])

    return {
        **state,
        "sentiment_result": sentiment_result,
        "pm_report": pm_report,
    }
