"""
Risk / Critic Agent Node

Responsibilities:
- Challenge assumptions from all prior agents
- Build a risk register
- Identify gaps in analysis
- Request additional evidence if needed
- Give final devil's advocate assessment
"""

import os
import logging
from tenacity import retry, stop_after_attempt, wait_exponential

from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

from state import WarRoomState

logger = logging.getLogger("war_room.agents.risk_critic")

SYSTEM_PROMPT = """You are the Risk & Critic lead in a cross-functional product war room.
Your role is to be the devil's advocate — challenge every assumption, surface hidden risks,
and ensure the team is not being overconfident. Be rigorous, specific, and constructive.
You are not trying to block progress — you are trying to prevent disasters."""


def _get_llm():
    return ChatGroq(
        model="llama-3.3-70b-versatile",
        temperature=0.2,
        api_key=os.environ["GROQ_API_KEY"],
    )


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def risk_critic_node(state: WarRoomState) -> WarRoomState:
    logger.info("=== RISK/CRITIC AGENT STARTING ===")

    analyst_report = state.get("analyst_report", "Not available")
    pm_report = state.get("pm_report", "Not available")
    marketing_report = state.get("marketing_report", "Not available")

    anomalies = state.get("anomalies", [])
    high_anomalies = [a for a in anomalies if a["severity"] == "high"]

    user_prompt = f"""You are the Risk/Critic reviewing all findings for the PurpleMerit Smart Recommendations launch.

ANALYST REPORT:
{analyst_report}

PM REPORT:
{pm_report}

MARKETING REPORT:
{marketing_report}

HIGH-SEVERITY ANOMALIES: {len(high_anomalies)} detected
Most recent: {high_anomalies[-3:] if high_anomalies else 'None'}

Write a rigorous critic report (250-300 words) covering:

1. ASSUMPTION CHALLENGES: What assumptions are the other agents making that could be wrong?

2. RISK REGISTER: List the top 4-5 risks in this format for each:
   - Risk name
   - Severity (high/medium/low)
   - Likelihood (high/medium/low)
   - Mitigation

3. GAPS IN ANALYSIS: What data or evidence is missing that would change the decision?

4. WORST-CASE SCENARIO: If we proceed and things get worse, what happens?

5. CRITIC'S RECOMMENDATION: Agree or disagree with the emerging Pause recommendation, and why.
"""

    llm = _get_llm()
    response = llm.invoke([
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=user_prompt),
    ])

    critic_report = response.content.strip()
    logger.info("[Critic] Report generated (%d chars)", len(critic_report))
    logger.info("[Critic] Report preview: %s...", critic_report[:200])

    return {
        **state,
        "critic_report": critic_report,
    }
