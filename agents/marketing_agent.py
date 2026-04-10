"""
Marketing / Comms Agent Node

Responsibilities:
- Assess customer perception and brand risk
- Draft internal and external communication guidance
- Recommend messaging strategy based on analyst + PM findings
"""

import os
import logging
from tenacity import retry, stop_after_attempt, wait_exponential

from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

from state import WarRoomState

logger = logging.getLogger("war_room.agents.marketing")

SYSTEM_PROMPT = """You are the Marketing & Communications lead in a cross-functional product war room.
Your role is to assess brand risk, customer perception, and draft communication strategy.
Balance transparency with brand protection. Be practical and specific about messaging."""


def _get_llm():
    return ChatGroq(
        model="llama-3.3-70b-versatile",
        temperature=0.3,
        api_key=os.environ["GROQ_API_KEY"],
    )


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def marketing_agent_node(state: WarRoomState) -> WarRoomState:
    logger.info("=== MARKETING AGENT STARTING ===")

    sentiment = state.get("sentiment_result", {})
    s = sentiment.get("summary", {})
    analyst_report = state.get("analyst_report", "Not available")
    pm_report = state.get("pm_report", "Not available")

    neg_pct = s.get("negative_pct", "unknown")
    overall = s.get("overall_sentiment", "unknown")
    top_themes = ", ".join(s.get("top_themes", []))
    neg_quote = s.get("representative_quotes", {}).get("negative", "")

    user_prompt = f"""You are assessing marketing and communications risk for the PurpleMerit Smart Recommendations launch.

CURRENT SITUATION:
- User sentiment: {overall} ({neg_pct}% negative feedback)
- Top complaint themes: {top_themes}
- Sample negative feedback: "{neg_quote}"
- Analyst finding: Multiple critical metrics breached (crash rate 2.4%, latency 421ms, support tickets 3.7x baseline)
- PM finding: 4 out of 5 success criteria breached; users reporting crashes, slowness, lost preferences

ANALYST SUMMARY:
{analyst_report[:400]}

PM SUMMARY:
{pm_report[:400]}

Write a concise marketing/comms report (200-250 words) covering:
1. Brand risk assessment — how bad is the reputational exposure?
2. Customer perception — what narrative is forming in public channels?
3. Internal communication guidance (what to tell the team)
4. External communication guidance (what to tell customers / post publicly)
5. Support team talking points for handling complaints
6. Your recommendation on timing — communicate now or wait for fix?
"""

    llm = _get_llm()
    response = llm.invoke([
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=user_prompt),
    ])

    marketing_report = response.content.strip()
    logger.info("[Marketing] Report generated (%d chars)", len(marketing_report))
    logger.info("[Marketing] Report preview: %s...", marketing_report[:200])

    return {
        **state,
        "marketing_report": marketing_report,
    }
