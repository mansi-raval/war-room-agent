"""
Tool 4: sentiment_summary(feedback_list) → dict

Uses Groq LLM to classify each feedback entry and extract themes.
"""

import os
import json
import logging
from tenacity import retry, stop_after_attempt, wait_exponential

from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

logger = logging.getLogger("war_room.tools.sentiment")


def _get_llm():
    return ChatGroq(
        model="llama-3.3-70b-versatile",
        temperature=0,
        api_key=os.environ["GROQ_API_KEY"],
    )


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def sentiment_summary(feedback_list: list) -> dict:
    """
    Classifies each feedback entry as positive / negative / neutral.
    Extracts top recurring themes.
    Returns counts, percentages, top themes, and representative quotes.
    """
    logger.info("[TOOL] sentiment_summary() called with %d entries", len(feedback_list))

    llm = _get_llm()

    # Build a condensed list for the LLM (just id + text)
    entries_text = "\n".join(
        f"[{e['id']}] ({e['source']}) {e['text']}" for e in feedback_list
    )

    system_prompt = """You are a product analytics assistant. Your job is to analyse user feedback entries and return a JSON object.

Return ONLY valid JSON with this exact structure:
{
  "classifications": [
    {"id": <int>, "sentiment": "positive"|"negative"|"neutral", "theme": "<one short theme label>"}
  ],
  "summary": {
    "positive_count": <int>,
    "negative_count": <int>,
    "neutral_count": <int>,
    "top_themes": ["<theme1>", "<theme2>", "<theme3>"],
    "representative_quotes": {
      "positive": "<one quote>",
      "negative": "<one quote>",
      "neutral": "<one quote>"
    },
    "overall_sentiment": "positive"|"mixed"|"negative"
  }
}

Theme labels must be short (2-4 words). Common themes to watch for: app crashes, slow performance, irrelevant recommendations, lost preferences, battery drain, billing issues, positive experience, neutral/no opinion."""

    user_prompt = f"Classify the following {len(feedback_list)} feedback entries:\n\n{entries_text}"

    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ])

    raw = response.content.strip()

    # Strip markdown code fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    result = json.loads(raw)

    # Add percentages
    total = len(feedback_list)
    s = result["summary"]
    s["positive_pct"] = round(s["positive_count"] / total * 100, 1)
    s["negative_pct"] = round(s["negative_count"] / total * 100, 1)
    s["neutral_pct"] = round(s["neutral_count"] / total * 100, 1)
    s["total_entries"] = total

    logger.info(
        "[TOOL] sentiment_summary() complete — pos=%d neg=%d neu=%d overall=%s",
        s["positive_count"], s["negative_count"], s["neutral_count"], s["overall_sentiment"],
    )
    return result
