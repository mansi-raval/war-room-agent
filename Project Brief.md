# War Room Multi-Agent System — Project Brief

## What To Build

A multi-agent system using **LangGraph + Groq (free tier)** that simulates a cross-functional "war room" during a product launch. The system analyzes a mock dashboard (metrics + user feedback) and produces a structured launch decision: **Proceed / Pause / Roll Back**, along with a concise action plan.

## Scenario

PurpleMerit is rolling out a new feature called "Smart Recommendations." During the first 10 days of rollout, metrics are shifting and user feedback is mixed. A cross-functional war room is convened to decide whether to continue rollout, pause, or roll back.

## Tech Stack

- **Python 3.11+**
- **LangGraph** — state machine orchestration
- **langchain-groq** — LLM provider (Groq free tier, Llama 3 70B or 8B)
- **Groq API key** loaded from `.env` via `python-dotenv`
- No paid APIs — everything runs on Groq's free tier

## Architecture: Hybrid Hub-and-Spoke

The Orchestrator is the central brain. It examines state and dynamically decides which agent to call next. Agents don't talk to each other directly — they report to the Orchestrator, which routes follow-ups.

### Two Phases:

**Phase 1 — Parallel Gathering:**
- Data Analyst Agent analyzes metrics (calls `analyze_metrics()` and `detect_anomalies()` tools)
- PM Agent analyzes user feedback (calls `sentiment_summary()` tool)
- These two run independently — they don't need each other's output

**Phase 2 — Dynamic Routing:**
- Orchestrator reads both outputs, then DECIDES who to call next:
  - If sentiment is mixed/negative → route to Marketing/Comms Agent
  - If numbers are clearly alarming → skip Marketing, go to Critic
  - If data is unclear → route back to Analyst for deeper analysis
- Marketing/Comms Agent assesses perception and drafts comms plan
- Risk/Critic Agent challenges all findings, flags gaps
- Orchestrator reads critique:
  - If Critic found gaps → route to the specific agent that needs to address them
  - If satisfied → proceed to Final Synthesis
- Cap re-analysis loops at 1-2 iterations to avoid burning API quota

**Final Synthesis:**
- Orchestrator aggregates all agent outputs into structured JSON decision

### LangGraph State Machine Flow:

```
START → Load Data → [Parallel: Analyst + PM]
                         │
                         ▼
                   Orchestrator decides (conditional edge)
                   ├── needs comms input? → Marketing → back to Orchestrator
                   ├── numbers unclear? → Analyst (re-analyze) → back to Orchestrator
                   └── ready for review? → Critic
                                              │
                                         Orchestrator reads critique
                                         ├── gaps found → route to specific agent
                                         └── satisfied → Final Synthesis → Output JSON
```

The KEY difference from a simple pipeline: the Orchestrator node contains LLM logic that examines current state and returns a **routing decision** (which agent to invoke next). In LangGraph, this is a conditional edge.

## Agent Definitions

### 1. Data Analyst Agent
- **Input:** Raw metrics (time series CSV)
- **Tools it calls:** `analyze_metrics()`, `detect_anomalies()`, `trend_comparison()`
- **Output:** Metric summary with trends, anomalies, and alerts
- **System prompt focus:** Quantitative analysis, statistical confidence, data-driven insights

### 2. PM Agent
- **Input:** User feedback entries + release notes
- **Tools it calls:** `sentiment_summary()`
- **Output:** User impact assessment, success criteria evaluation, initial go/no-go framing
- **System prompt focus:** Product thinking, user impact, success criteria

### 3. Marketing/Comms Agent
- **Input:** All prior agent outputs (analyst + PM summaries)
- **Output:** Customer perception assessment, internal/external messaging guidance
- **System prompt focus:** Brand risk, communication strategy, stakeholder messaging

### 4. Risk/Critic Agent
- **Input:** All prior agent outputs
- **Output:** Challenges to assumptions, risk register, gaps in analysis, requests for more evidence
- **System prompt focus:** Devil's advocate, safety-first, edge cases, what could go wrong

### 5. Orchestrator (not an LLM agent — it's the router logic)
- Examines current state
- Uses LLM to decide which agent to call next (returns a routing string)
- After all agents have contributed, synthesizes final JSON output

## Tools (Must Be Called Programmatically by Agents)

### Tool 1: `analyze_metrics(metrics_df) → dict`
- Computes rolling averages, day-over-day deltas, percentage changes
- Pure Python (pandas), no LLM needed
- Returns: dict with per-metric trends and summary stats

### Tool 2: `detect_anomalies(metrics_df, thresholds) → list`
- Flags metrics exceeding configurable thresholds
- E.g., crash rate > 2%, latency p95 > 500ms, support tickets > 150% baseline
- Returns: list of anomaly alerts with severity

### Tool 3: `sentiment_summary(feedback_list) → dict`
- Classifies each feedback entry as positive/negative/neutral
- Extracts top recurring themes
- Uses LLM (via Groq) for classification
- Returns: dict with counts, percentages, top themes, representative quotes

### Tool 4: `trend_comparison(metrics_df, launch_day) → dict`
- Compares pre-launch vs post-launch metric windows
- Returns: direction + magnitude of change per metric

## Mock Data To Create

### A) Metrics (data/metrics.csv) — 10 days, 8 metrics
Create realistic data where SOME metrics are concerning:
- **DAU** — trending up (good)
- **Signup conversion** — stable (neutral)
- **D1 Retention** — slight dip post-launch (concerning)
- **D7 Retention** — dropping (bad)
- **Crash rate** — spiked from ~0.8% to ~2.4% on day 7 (bad)
- **API latency p95** — increased from ~180ms to ~420ms (bad)
- **Payment success rate** — slight dip (concerning)
- **Support ticket volume** — 2x increase post-launch (bad)
- **Feature adoption funnel** — 60% start, only 25% complete (mixed)

The data should tell a story: the feature is driving engagement (DAU up) but has quality issues (crashes, latency) and users are struggling (support tickets, low funnel completion).

### B) User Feedback (data/feedback.json) — 35 entries
A JSON array of objects with `id`, `text`, `source` (app_review/support_ticket/social_media), `timestamp`
Mix:
- ~10 positive ("love the new recommendations!", "finally useful suggestions")
- ~8 neutral ("noticed some changes", "seems different")
- ~17 negative ("app keeps crashing", "recommendations are irrelevant", "so slow now", "lost my saved preferences")
- Include repeated themes: crashes (5+ mentions), slowness (3+ mentions), irrelevant recommendations (3+ mentions)
- Include 2-3 outliers: one about an unrelated billing issue, one in broken English

### C) Release Notes (data/release_notes.md)
Short markdown describing:
- Feature: Smart Recommendations engine powered by collaborative filtering
- Changes: New recommendation API, updated home feed, personalization model
- Known issues: "Cold start" for new users, slightly higher memory usage expected
- Rollout: 30% of users on Day 1, full rollout by Day 10

## Required Output (output/decision.json)

```json
{
  "decision": "Pause",
  "confidence_score": 0.72,
  "confidence_increase_factors": [
    "24-hour crash rate monitoring after hotfix",
    "A/B test comparing recommendation relevance"
  ],
  "rationale": {
    "key_drivers": ["..."],
    "metric_references": ["..."],
    "feedback_summary": "..."
  },
  "risk_register": [
    {
      "risk": "...",
      "severity": "high/medium/low",
      "likelihood": "high/medium/low",
      "mitigation": "..."
    }
  ],
  "action_plan_48h": [
    {
      "action": "...",
      "owner": "Engineering/PM/Marketing/Support",
      "timeline": "immediate/24h/48h",
      "priority": "P0/P1/P2"
    }
  ],
  "communication_plan": {
    "internal": "...",
    "external": "...",
    "support_team_guidance": "..."
  },
  "agent_contributions": {
    "data_analyst": "...",
    "pm": "...",
    "marketing": "...",
    "risk_critic": "..."
  }
}
```

## Project Structure

```
war-room-agent/
├── README.md
├── requirements.txt
├── .env.example              # GROQ_API_KEY=your_key_here
├── main.py                   # Entry point — runs the graph
├── graph.py                  # LangGraph state machine definition with conditional edges
├── state.py                  # TypedDict state schema
├── agents/
│   ├── __init__.py
│   ├── data_analyst.py       # Data Analyst agent node
│   ├── pm_agent.py           # PM agent node
│   ├── marketing_agent.py    # Marketing/Comms agent node
│   ├── risk_critic.py        # Risk/Critic agent node
│   └── orchestrator.py       # Orchestrator router logic + final synthesis
├── tools/
│   ├── __init__.py
│   ├── metric_analysis.py    # analyze_metrics(), detect_anomalies()
│   ├── sentiment.py          # sentiment_summary()
│   └── trend_compare.py      # trend_comparison()
├── data/
│   ├── metrics.csv           # 10-day time series, 8+ metrics
│   ├── feedback.json         # 35 user feedback entries
│   └── release_notes.md      # Feature description + known issues
└── output/
    └── decision.json         # Final structured output (generated on run)
```

## Traceability Requirements

- Use Python `logging` module with a custom formatter
- Log every agent invocation: agent name, input summary, tool calls made, output summary
- Log orchestrator routing decisions: "Routing to Marketing because sentiment is mixed"
- Log tool calls: tool name, input params, output summary
- Save logs to `output/trace.log` AND print to console
- Include timestamps

## README.md Must Include

- Project description
- Setup instructions (Python version, pip install, .env setup)
- How to get a free Groq API key
- How to run: `python main.py`
- Expected output description
- Where traces/logs are located
- Architecture overview (brief)

## Implementation Notes

- Use `langchain-groq` ChatGroq with model `llama-3.3-70b-versatile` (or `llama-3.1-8b-instant` as fallback for rate limits)
- All agent functions should be LangGraph nodes that take state and return updated state
- The orchestrator's routing decision should be a conditional edge in LangGraph
- Tools should be regular Python functions decorated or registered so agents can call them
- Handle Groq rate limits gracefully — add retry logic with backoff
- Keep prompts concise to stay within free tier token limits
- Use structured output parsing (JSON mode or output parsers) for the final decision

## Key Assessment Criteria Being Hit

1. ✅ Multi-agent orchestration with clear separation + coordinator
2. ✅ Dynamic routing (not just sequential pipeline)
3. ✅ At least 2 tools called programmatically (we have 4)
4. ✅ Structured JSON final output
5. ✅ Traceability via logs
6. ✅ Agent interaction through shared state + orchestrator routing