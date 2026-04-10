"""
Orchestrator Node

Two responsibilities:
1. orchestrator_node — reads current state, uses LLM to decide which agent to call next
   (this drives the conditional edge in LangGraph)
2. synthesize_node — aggregates all agent outputs into the final structured JSON decision
"""

import os
import json
import logging
from tenacity import retry, stop_after_attempt, wait_exponential

from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

from state import WarRoomState

logger = logging.getLogger("war_room.agents.orchestrator")

ORCHESTRATOR_SYSTEM = """You are the War Room Orchestrator. Your job is to read the current state of the war room
and decide which agent to call next, or whether to proceed to final synthesis.

You must respond with ONLY one of these exact strings:
- "marketing" — route to Marketing/Comms agent (when sentiment is mixed/negative and comms assessment is missing)
- "critic" — route to Risk/Critic agent (when analyst and PM reports exist and critic hasn't run yet)
- "analyst" — route back to Data Analyst for deeper analysis (when data is unclear or incomplete)
- "synthesize" — proceed to final synthesis (when all agents have contributed)

No explanation. Just the routing word."""

SYNTHESIZER_SYSTEM = """You are the War Room Orchestrator producing the final structured decision.
You must synthesize all agent inputs into a comprehensive JSON decision document.
Return ONLY valid JSON — no markdown, no explanation outside the JSON."""


def _get_llm(temperature=0):
    return ChatGroq(
        model="llama-3.3-70b-versatile",
        temperature=temperature,
        api_key=os.environ["GROQ_API_KEY"],
    )


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def orchestrator_node(state: WarRoomState) -> WarRoomState:
    """
    Reads state and returns a routing_decision string.
    This is called as a conditional edge function in LangGraph.
    """
    logger.info("=== ORCHESTRATOR ROUTING NODE ===")

    has_analyst = bool(state.get("analyst_report"))
    has_pm = bool(state.get("pm_report"))
    has_marketing = bool(state.get("marketing_report"))
    has_critic = bool(state.get("critic_report"))
    iteration = state.get("iteration_count", 0)

    logger.info(
        "[Orchestrator] State: analyst=%s pm=%s marketing=%s critic=%s iteration=%d",
        has_analyst, has_pm, has_marketing, has_critic, iteration,
    )

    # Hard rules first (no LLM needed for obvious cases)
    if not has_analyst or not has_pm:
        # Should not happen — parallel phase ensures both run first
        routing = "analyst"
        logger.info("[Orchestrator] Routing → analyst (missing initial reports)")
    elif has_analyst and has_pm and has_marketing and has_critic:
        routing = "synthesize"
        logger.info("[Orchestrator] Routing → synthesize (all agents complete)")
    else:
        # Use LLM for dynamic routing decision
        sentiment = state.get("sentiment_result", {})
        overall_sentiment = sentiment.get("summary", {}).get("overall_sentiment", "unknown")

        prompt = f"""Current war room state:
- Analyst report: {"COMPLETE" if has_analyst else "MISSING"}
- PM report: {"COMPLETE" if has_pm else "MISSING"}
- Marketing report: {"COMPLETE" if has_marketing else "MISSING"}
- Critic report: {"COMPLETE" if has_critic else "MISSING"}
- Overall user sentiment: {overall_sentiment}
- Iteration count: {iteration} (max 2)

Based on this state, what is the next step?"""

        llm = _get_llm(temperature=0)
        response = llm.invoke([
            SystemMessage(content=ORCHESTRATOR_SYSTEM),
            HumanMessage(content=prompt),
        ])

        routing = response.content.strip().lower().strip('"').strip("'")
        # Validate response
        valid_routes = {"marketing", "critic", "analyst", "synthesize"}
        if routing not in valid_routes:
            # Fallback logic
            if not has_marketing:
                routing = "marketing"
            elif not has_critic:
                routing = "critic"
            else:
                routing = "synthesize"

        logger.info("[Orchestrator] LLM routing decision → %s", routing)

    return {
        **state,
        "routing_decision": routing,
        "iteration_count": state.get("iteration_count", 0) + 1,
    }


def route_after_orchestrator(state: WarRoomState) -> str:
    """
    Pure routing function used as the conditional edge in LangGraph.
    Returns the next node name based on routing_decision in state.
    """
    decision = state.get("routing_decision", "synthesize")
    logger.info("[Orchestrator] Conditional edge → %s", decision)
    return decision


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def synthesize_node(state: WarRoomState) -> WarRoomState:
    """
    Final synthesis: aggregates all agent reports into structured JSON decision.
    """
    logger.info("=== SYNTHESIZER NODE STARTING ===")

    analyst_report = state.get("analyst_report", "")
    pm_report = state.get("pm_report", "")
    marketing_report = state.get("marketing_report", "")
    critic_report = state.get("critic_report", "")

    anomalies = state.get("anomalies", [])
    high_anomalies = [a for a in anomalies if a["severity"] == "high"]
    sentiment = state.get("sentiment_result", {}).get("summary", {})

    user_prompt = f"""Synthesize the following war room reports into a final structured decision for the PurpleMerit Smart Recommendations launch.

ANALYST REPORT:
{analyst_report}

PM REPORT:
{pm_report}

MARKETING REPORT:
{marketing_report}

RISK/CRITIC REPORT:
{critic_report}

KEY DATA POINTS:
- High-severity anomalies: {len(high_anomalies)}
- User sentiment: {sentiment.get('overall_sentiment', 'unknown')} ({sentiment.get('negative_pct', 0)}% negative)
- Crash rate day 10: 2.4% (threshold: 1.5%)
- API latency p95 day 10: 421ms (threshold: 300ms)
- Support tickets day 10: 168 (baseline: ~46)

Return ONLY this JSON structure (no markdown, no extra text):
{{
  "decision": "Pause",
  "confidence_score": 0.0,
  "confidence_increase_factors": [],
  "rationale": {{
    "key_drivers": [],
    "metric_references": [],
    "feedback_summary": ""
  }},
  "risk_register": [
    {{
      "risk": "",
      "severity": "",
      "likelihood": "",
      "mitigation": ""
    }}
  ],
  "action_plan_48h": [
    {{
      "action": "",
      "owner": "",
      "timeline": "",
      "priority": ""
    }}
  ],
  "communication_plan": {{
    "internal": "",
    "external": "",
    "support_team_guidance": ""
  }},
  "agent_contributions": {{
    "data_analyst": "",
    "pm": "",
    "marketing": "",
    "risk_critic": ""
  }}
}}

Rules:
- decision must be exactly one of: "Proceed", "Pause", "Roll Back"
- confidence_score must be a float between 0.0 and 1.0
- Include at least 3 key_drivers, 3 metric_references
- Include at least 4 risks in risk_register
- Include at least 6 actions in action_plan_48h with mixed owners and timelines
- agent_contributions should be 1-2 sentence summaries of each agent's key finding
"""

    llm = _get_llm(temperature=0)
    response = llm.invoke([
        SystemMessage(content=SYNTHESIZER_SYSTEM),
        HumanMessage(content=user_prompt),
    ])

    raw = response.content.strip()

    # Strip markdown fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    final_decision = json.loads(raw)
    logger.info("[Synthesizer] Final decision: %s (confidence: %s)",
                final_decision.get("decision"), final_decision.get("confidence_score"))

    return {
        **state,
        "final_decision": final_decision,
    }
