"""
Tool 3: trend_comparison(df, launch_day) → dict

Compares pre-launch vs post-launch metric windows.
"""

import pandas as pd
import logging

logger = logging.getLogger("war_room.tools.trend_compare")


def trend_comparison(df: pd.DataFrame, launch_day: str = "2024-03-04") -> dict:
    """
    Splits the dataframe at launch_day and compares averages
    of each metric pre-launch vs post-launch.

    Returns direction + magnitude of change per metric.
    """
    logger.info("[TOOL] trend_comparison() called, launch_day=%s", launch_day)

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    launch_dt = pd.to_datetime(launch_day)

    pre = df[df["date"] < launch_dt]
    post = df[df["date"] >= launch_dt]

    if pre.empty:
        logger.warning("[TOOL] trend_comparison(): no pre-launch data found")
        return {"error": "No pre-launch data available"}

    numeric_cols = [c for c in df.columns if c != "date"]
    result = {}

    for col in numeric_cols:
        pre_avg = pre[col].mean()
        post_avg = post[col].mean()

        if pd.isna(pre_avg) or pre_avg == 0:
            continue

        delta = post_avg - pre_avg
        pct_change = (delta / pre_avg) * 100
        direction = "improved" if delta > 0 else ("degraded" if delta < 0 else "stable")

        # For metrics where higher is bad
        inverse_metrics = {"crash_rate_pct", "api_latency_p95_ms", "support_tickets"}
        if col in inverse_metrics:
            direction = "degraded" if delta > 0 else ("improved" if delta < 0 else "stable")

        result[col] = {
            "pre_launch_avg": round(float(pre_avg), 2),
            "post_launch_avg": round(float(post_avg), 2),
            "absolute_change": round(float(delta), 2),
            "pct_change": round(float(pct_change), 1),
            "direction": direction,
        }

    logger.info("[TOOL] trend_comparison() complete — %d metrics compared", len(result))
    return {
        "launch_day": launch_day,
        "pre_launch_days": len(pre),
        "post_launch_days": len(post),
        "comparisons": result,
    }
