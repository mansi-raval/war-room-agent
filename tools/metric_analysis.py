"""
Tool 1: analyze_metrics(df) → dict
Tool 2: detect_anomalies(df, thresholds) → list

Pure pandas — no LLM calls.
"""

import pandas as pd
import logging

logger = logging.getLogger("war_room.tools.metric_analysis")

# Default alert thresholds
DEFAULT_THRESHOLDS = {
    "crash_rate_pct": {"max": 1.5, "severity": "high"},
    "api_latency_p95_ms": {"max": 300, "severity": "high"},
    "d1_retention_pct": {"min": 38.0, "severity": "medium"},
    "d7_retention_pct": {"min": 24.0, "severity": "medium"},
    "payment_success_rate_pct": {"min": 96.5, "severity": "high"},
    "support_tickets": {"max": 120, "severity": "medium"},
    "feature_funnel_completion_pct": {"min": 28.0, "severity": "medium"},
}


def analyze_metrics(df: pd.DataFrame) -> dict:
    """
    Computes rolling averages, day-over-day deltas, and percentage changes
    for all numeric metrics in the dataframe.

    Returns a dict with per-metric trends and a high-level summary.
    """
    logger.info("[TOOL] analyze_metrics() called with %d rows", len(df))

    numeric_cols = [c for c in df.columns if c != "date"]
    result = {}

    for col in numeric_cols:
        series = df[col].dropna()
        if len(series) == 0:
            continue

        first_val = series.iloc[0]
        last_val = series.iloc[-1]
        delta = last_val - first_val
        pct_change = (delta / first_val * 100) if first_val != 0 else 0.0
        rolling_avg = series.rolling(window=3, min_periods=1).mean().iloc[-1]

        # Day-over-day change for last day
        dod = series.diff().iloc[-1] if len(series) > 1 else 0.0

        direction = "up" if delta > 0 else ("down" if delta < 0 else "flat")

        result[col] = {
            "first_value": round(float(first_val), 2),
            "last_value": round(float(last_val), 2),
            "total_change": round(float(delta), 2),
            "pct_change": round(float(pct_change), 1),
            "direction": direction,
            "rolling_3d_avg": round(float(rolling_avg), 2),
            "last_dod_change": round(float(dod), 2),
        }

    summary = {
        "total_days": len(df),
        "date_range": f"{df['date'].iloc[0]} to {df['date'].iloc[-1]}",
        "metrics": result,
    }

    logger.info("[TOOL] analyze_metrics() complete — %d metrics analysed", len(result))
    return summary


def detect_anomalies(df: pd.DataFrame, thresholds: dict = None) -> list:
    """
    Flags metric values on each day that exceed configured thresholds.
    Returns a list of anomaly alerts sorted by severity.
    """
    logger.info("[TOOL] detect_anomalies() called")

    if thresholds is None:
        thresholds = DEFAULT_THRESHOLDS

    alerts = []
    severity_order = {"high": 0, "medium": 1, "low": 2}

    for _, row in df.iterrows():
        date = str(row["date"])
        for metric, rules in thresholds.items():
            if metric not in df.columns:
                continue
            value = row[metric]
            if pd.isna(value):
                continue

            triggered = False
            direction = ""
            threshold_val = 0

            if "max" in rules and value > rules["max"]:
                triggered = True
                direction = "above"
                threshold_val = rules["max"]
            elif "min" in rules and value < rules["min"]:
                triggered = True
                direction = "below"
                threshold_val = rules["min"]

            if triggered:
                alerts.append({
                    "date": date,
                    "metric": metric,
                    "value": round(float(value), 2),
                    "threshold": threshold_val,
                    "direction": direction,
                    "severity": rules["severity"],
                })

    alerts.sort(key=lambda a: (severity_order.get(a["severity"], 99), a["date"]))

    logger.info("[TOOL] detect_anomalies() found %d anomaly alerts", len(alerts))
    return alerts
