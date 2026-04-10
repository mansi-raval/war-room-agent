"""
War Room Agent — Entry Point

Usage:
    python main.py

Reads GROQ_API_KEY from .env
Outputs: output/decision.json  and  output/trace.log
"""

import os
import sys
import json
import logging
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv

# Load env vars before any agent imports
load_dotenv()

if not os.environ.get("GROQ_API_KEY"):
    print("ERROR: GROQ_API_KEY not set. Copy .env.example to .env and add your key.")
    sys.exit(1)

# --- Logging setup ---
Path("output").mkdir(exist_ok=True)

log_formatter = logging.Formatter(
    fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

root_logger = logging.getLogger()
root_logger.setLevel(logging.INFO)

# Console handler
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(log_formatter)
root_logger.addHandler(console_handler)

# File handler
file_handler = logging.FileHandler("output/trace.log", mode="w")
file_handler.setFormatter(log_formatter)
root_logger.addHandler(file_handler)

logger = logging.getLogger("war_room.main")

# --- Now import graph (after env + logging are set up) ---
from graph import build_graph

DATA_DIR = Path(__file__).parent / "data"
OUTPUT_DIR = Path(__file__).parent / "output"


def main():
    logger.info("=" * 60)
    logger.info("PurpleMerit War Room Agent — Starting")
    logger.info("Timestamp: %s", datetime.now().isoformat())
    logger.info("=" * 60)

    # Build and compile the LangGraph state machine
    logger.info("[Main] Building LangGraph state machine...")
    app = build_graph()

    # Initial state
    initial_state = {
        "metrics_csv_path": str(DATA_DIR / "metrics.csv"),
        "feedback_json_path": str(DATA_DIR / "feedback.json"),
        "release_notes_path": str(DATA_DIR / "release_notes.md"),
        # All other fields start as None / 0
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

    logger.info("[Main] Invoking graph...")
    logger.info("[Main] Input paths: %s", {
        "metrics": initial_state["metrics_csv_path"],
        "feedback": initial_state["feedback_json_path"],
        "release_notes": initial_state["release_notes_path"],
    })

    # Run the graph
    final_state = app.invoke(initial_state)

    # --- Save output ---
    decision = final_state.get("final_decision")

    if decision is None:
        logger.error("[Main] No final decision produced — check trace.log for errors")
        sys.exit(1)

    output_path = OUTPUT_DIR / "decision.json"
    with open(output_path, "w") as f:
        json.dump(decision, f, indent=2)

    logger.info("=" * 60)
    logger.info("[Main] WAR ROOM DECISION: %s", decision.get("decision", "UNKNOWN").upper())
    logger.info("[Main] Confidence Score: %s", decision.get("confidence_score"))
    logger.info("[Main] Output saved to: %s", output_path)
    logger.info("[Main] Trace log saved to: output/trace.log")
    logger.info("=" * 60)

    # Print final decision to stdout
    print("\n" + "=" * 60)
    print("FINAL WAR ROOM DECISION")
    print("=" * 60)
    print(json.dumps(decision, indent=2))
    print("=" * 60)

    return decision


if __name__ == "__main__":
    main()
