# PurpleMerit War Room Agent

A multi-agent system built with **LangGraph + Groq** that simulates a cross-functional "war room" during a product launch. The system ingests mock product metrics and user feedback, runs them through four specialist AI agents (Data Analyst, Product Manager, Marketing/Comms, and Risk/Critic), and produces a structured launch decision: **Proceed / Pause / Roll Back** — along with a full action plan, risk register, and communication strategy.

Built for the PurpleMerit Technologies assessment.

---

## Table of Contents

1. [Scenario](#scenario)
2. [Architecture](#architecture)
3. [Agents](#agents)
4. [Tools](#tools)
5. [State Schema](#state-schema)
6. [Project Structure](#project-structure)
7. [Setup](#setup)
8. [How to Run](#how-to-run)
9. [Output](#output)
10. [Example Run](#example-run)
11. [Environment Variables](#environment-variables)

---

## Scenario

PurpleMerit is rolling out a new feature called **"Smart Recommendations"**. During the first 10 days of rollout, several metrics begin shifting and user feedback is mixed. A cross-functional war room must decide whether to continue rollout, pause, or roll back — and what to do next.

The system simulates this cross-functional decision-making autonomously.

---

## Architecture

The system uses a **hybrid hub-and-spoke** topology orchestrated by a LangGraph state machine. The Orchestrator is the central brain — it examines state after every agent runs and dynamically decides which agent to call next. Agents do not talk to each other directly; they read from and write to a shared `WarRoomState`.

### High-Level Flow

```
                          ┌─────────────┐
                          │  load_data  │
                          └──────┬──────┘
                                 │
                                 ▼
                          ┌─────────────┐
                          │ Data Analyst│ ◄──── tools: analyze_metrics
                          │    Agent    │        detect_anomalies
                          └──────┬──────┘        trend_comparison
                                 │
                                 ▼
                          ┌─────────────┐
                          │   PM Agent  │ ◄──── tools: sentiment_summary
                          └──────┬──────┘
                                 │
                                 ▼
                       ┌──────────────────┐
                       │   Orchestrator   │◄──────────────┐
                       │ (LLM router node)│               │
                       └────────┬─────────┘               │
                                │                         │
              ┌─────────────────┼─────────────────┐       │
              │                 │                 │       │
        "marketing"          "critic"         "analyst"   │
              │                 │                 │       │
              ▼                 ▼                 ▼       │
      ┌────────────┐    ┌────────────┐    ┌──────────────┴┐
      │ Marketing  │    │Risk/Critic │    │  Data Analyst │
      │   Agent    │    │   Agent    │    │  (re-analysis)│
      └──────┬─────┘    └──────┬─────┘    └──────┬────────┘
             │                 │                 │
             └─────────────────┴─────────────────┘
                               │
                         "synthesize"
                               │
                               ▼
                       ┌───────────────┐
                       │  Synthesizer  │
                       │     Node      │
                       └───────┬───────┘
                               │
                               ▼
                     output/decision.json
```

### Two Phases

**Phase 1 — Initial Gathering**
The Data Analyst runs first (quantitative analysis) followed by the PM (feedback/user impact). These two populate the state with metric trends, anomalies, and sentiment results.

**Phase 2 — Dynamic Routing**
The Orchestrator reads the current state and uses an LLM call to decide what to do next. Its routing options are:
- `"marketing"` → run Marketing/Comms agent
- `"critic"` → run Risk/Critic agent
- `"analyst"` → re-run Data Analyst for deeper analysis
- `"synthesize"` → all agents have contributed; produce final JSON

The Orchestrator re-enters after each agent completes. Once all four agents have produced reports, it routes to `synthesize`, which aggregates everything into the final structured JSON decision.

### Why Dynamic Routing?

The key difference from a simple sequential pipeline is that the Orchestrator uses an LLM call to decide who speaks next. In one run it might route Critic → Marketing, in another Marketing → Critic, depending on which signals are strongest. This mirrors how a real cross-functional war room actually works.

---

## Agents

All agents are implemented as **LangGraph nodes** — Python functions that take a `WarRoomState` and return an updated `WarRoomState`.

| Agent | File | Role | Tools Used |
|---|---|---|---|
| **Data Analyst** | `agents/data_analyst.py` | Quantitative metric analysis, anomaly flagging, pre/post-launch trend comparison | `analyze_metrics()`, `detect_anomalies()`, `trend_comparison()` |
| **Product Manager** | `agents/pm_agent.py` | User impact assessment, success criteria evaluation, initial go/no-go framing | `sentiment_summary()` |
| **Marketing / Comms** | `agents/marketing_agent.py` | Brand risk, customer perception, internal + external messaging strategy | — (reads prior reports from state) |
| **Risk / Critic** | `agents/risk_critic.py` | Devil's advocate, risk register, gap analysis, worst-case scenarios | — (reads prior reports from state) |
| **Orchestrator** | `agents/orchestrator.py` | LLM-driven router + final JSON synthesizer | — (routing logic + synthesis) |

Each agent has a distinct system prompt that shapes its "personality" and keeps its analysis focused on its domain. All agents use Groq's `llama-3.3-70b-versatile` model via `langchain-groq`.

---

## Tools

Tools are plain Python functions that agents call programmatically. They are the *calculators* of the system — deterministic, testable, and (mostly) LLM-free.

### 1. `analyze_metrics(df) → dict`
**File:** `tools/metric_analysis.py`
**Type:** Pure pandas, no LLM
Computes per-metric: first value, last value, total change, % change, direction (up/down/flat), 3-day rolling average, and day-over-day change.

### 2. `detect_anomalies(df, thresholds) → list`
**File:** `tools/metric_analysis.py`
**Type:** Pure pandas, no LLM
Scans every day × every metric and flags values that breach configured thresholds. Returns a severity-sorted list of alerts.

Default thresholds:
- `crash_rate_pct` > 1.5% → high
- `api_latency_p95_ms` > 300ms → high
- `payment_success_rate_pct` < 96.5% → high
- `d1_retention_pct` < 38% → medium
- `d7_retention_pct` < 24% → medium
- `support_tickets` > 120 → medium
- `feature_funnel_completion_pct` < 28% → medium

### 3. `trend_comparison(df, launch_day) → dict`
**File:** `tools/trend_compare.py`
**Type:** Pure pandas, no LLM
Splits the metrics at launch day and computes pre-launch vs post-launch averages for every metric. Direction labels account for "inverse" metrics (crash rate, latency, support tickets — where up is bad).

### 4. `sentiment_summary(feedback_list) → dict`
**File:** `tools/sentiment.py`
**Type:** LLM-backed (Groq)
Classifies each feedback entry as positive / negative / neutral, tags each with a theme, counts totals, extracts top recurring themes, picks representative quotes, and determines overall sentiment.

---

## State Schema

The shared state (`state.py`) is a `TypedDict` that every node reads from and writes to:

```python
class WarRoomState(TypedDict):
    # Input paths
    metrics_csv_path: str
    feedback_json_path: str
    release_notes_path: str

    # Tool outputs
    metrics_analysis: Optional[dict]
    anomalies: Optional[list]
    trend_comparison: Optional[dict]
    sentiment_result: Optional[dict]

    # Agent reports
    analyst_report: Optional[str]
    pm_report: Optional[str]
    marketing_report: Optional[str]
    critic_report: Optional[str]

    # Orchestrator routing
    routing_decision: Optional[str]
    iteration_count: int

    # Final output
    final_decision: Optional[dict]
```

---

## Project Structure

```
war-room-agent/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── main.py                    # Entry point
├── graph.py                   # LangGraph state machine definition
├── state.py                   # TypedDict state schema
├── agents/
│   ├── __init__.py
│   ├── data_analyst.py        # Data Analyst agent node
│   ├── pm_agent.py            # PM agent node
│   ├── marketing_agent.py     # Marketing/Comms agent node
│   ├── risk_critic.py         # Risk/Critic agent node
│   └── orchestrator.py        # Router + final synthesizer
├── tools/
│   ├── __init__.py
│   ├── metric_analysis.py     # analyze_metrics(), detect_anomalies()
│   ├── trend_compare.py       # trend_comparison()
│   └── sentiment.py           # sentiment_summary() — uses Groq LLM
├── data/
│   ├── metrics.csv            # 10-day mock metrics (9 KPIs)
│   ├── feedback.json          # 35 mock user feedback entries
│   └── release_notes.md       # Feature description, known issues, success criteria
└── output/                    # Generated on run
    ├── decision.json          # Final structured decision
    └── trace.log              # Full trace of agent invocations and tool calls
```

---

## Setup

### Prerequisites
- **Python 3.11+** (tested on 3.11 and 3.14)
- A free **Groq API key** — get one at [console.groq.com](https://console.groq.com)

### Installation

```bash
# 1. Clone the repo
git clone https://github.com/<your-username>/war-room-agent.git
cd war-room-agent

# 2. Create a virtual environment
python3 -m venv venv
source venv/bin/activate        # On Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure your Groq API key
cp .env.example .env
# Open .env and paste your key:
# GROQ_API_KEY=gsk_your_actual_key_here
```

Alternatively, instead of using a `.env` file, you can export the key in your shell:
```bash
export GROQ_API_KEY="gsk_your_actual_key_here"
```

---

## How to Run

Once setup is complete, simply run:

```bash
python main.py
```

The system will:
1. Load mock data from `data/`
2. Initialize the LangGraph state machine
3. Run the multi-agent pipeline (Analyst → PM → Orchestrator → [Critic, Marketing] → Synthesize)
4. Print the final JSON decision to the console
5. Save the decision to `output/decision.json`
6. Save the full trace log to `output/trace.log`

**Expected runtime:** ~10–30 seconds (4–7 Groq API calls depending on routing)

---

## Output

### `output/decision.json`

Structured final decision containing:

| Field | Description |
|---|---|
| `decision` | One of `"Proceed"`, `"Pause"`, `"Roll Back"` |
| `confidence_score` | Float between 0.0 and 1.0 |
| `confidence_increase_factors` | What evidence would raise confidence |
| `rationale` | Key drivers, metric references, feedback summary |
| `risk_register` | Top risks with severity, likelihood, mitigation |
| `action_plan_48h` | Prioritized actions with owners and timelines |
| `communication_plan` | Internal, external, and support team guidance |
| `agent_contributions` | 1–2 line summary from each agent |

### `output/trace.log`

Full timestamped trace showing:
- Every agent invocation (start, end, report preview)
- Every tool call (tool name, inputs, output summary)
- Every orchestrator routing decision with reasoning
- Every LLM API call to Groq

---

## Example Run

```
2026-04-09 22:05:17 | INFO | war_room.main | PurpleMerit War Room Agent — Starting
2026-04-09 22:05:17 | INFO | war_room.graph | === LOAD DATA NODE ===
2026-04-09 22:05:17 | INFO | war_room.agents.data_analyst | === DATA ANALYST AGENT STARTING ===
2026-04-09 22:05:17 | INFO | war_room.tools.metric_analysis | [TOOL] analyze_metrics() complete — 9 metrics analysed
2026-04-09 22:05:17 | INFO | war_room.tools.metric_analysis | [TOOL] detect_anomalies() found 31 anomaly alerts
2026-04-09 22:05:17 | INFO | war_room.tools.trend_compare | [TOOL] trend_comparison() complete — 8 metrics compared
2026-04-09 22:05:19 | INFO | war_room.agents.data_analyst | [Analyst] Report generated (1342 chars)
2026-04-09 22:05:19 | INFO | war_room.agents.pm | === PM AGENT STARTING ===
2026-04-09 22:05:21 | INFO | war_room.tools.sentiment | [TOOL] sentiment_summary() complete — pos=5 neg=24 neu=6 overall=negative
2026-04-09 22:05:22 | INFO | war_room.agents.orchestrator | [Orchestrator] LLM routing decision → critic
2026-04-09 22:05:24 | INFO | war_room.agents.risk_critic | [Critic] Report generated (2157 chars)
2026-04-09 22:05:24 | INFO | war_room.agents.orchestrator | [Orchestrator] LLM routing decision → marketing
2026-04-09 22:05:26 | INFO | war_room.agents.marketing | [Marketing] Report generated (1446 chars)
2026-04-09 22:05:26 | INFO | war_room.agents.orchestrator | [Orchestrator] Routing → synthesize (all agents complete)
2026-04-09 22:05:28 | INFO | war_room.agents.orchestrator | [Synthesizer] Final decision: Roll Back (confidence: 0.9)
2026-04-09 22:05:28 | INFO | war_room.main | [Main] WAR ROOM DECISION: ROLL BACK
```

Final decision snippet (`output/decision.json`):

```json
{
  "decision": "Roll Back",
  "confidence_score": 0.9,
  "rationale": {
    "key_drivers": ["Technical instability", "User churn", "Reputation damage"],
    "metric_references": [
      "Crash rate (2.4% vs <1.5%)",
      "API latency p95 (421ms vs <300ms)",
      "Support tickets (373% vs ≤120% baseline)"
    ]
  },
  "risk_register": [...],
  "action_plan_48h": [...],
  "communication_plan": {...}
}
```

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `GROQ_API_KEY` | Yes | Your Groq API key (free tier at [console.groq.com](https://console.groq.com)) |

---

## Model & Rate Limits

The system uses `llama-3.3-70b-versatile` via Groq's free tier. Each run makes ~5–7 LLM calls:
- 1x sentiment analysis
- 1x Data Analyst report
- 1x PM report
- 1–2x Orchestrator routing decisions
- 1x Marketing report
- 1x Critic report
- 1x Final synthesis

If you hit rate limits, you can swap the model in the `_get_llm()` function in each agent file to the faster `llama-3.1-8b-instant`.

All agents include automatic retry logic with exponential backoff via `tenacity`.

---

## Tech Stack

- **Python 3.11+**
- **LangGraph** — state machine orchestration
- **langchain-groq** — LLM provider integration
- **pandas** — metric analysis
- **python-dotenv** — env var management
- **tenacity** — retry logic with exponential backoff

---

## License

Built for the PurpleMerit Technologies assessment.
