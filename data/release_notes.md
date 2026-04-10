# Release Notes — Smart Recommendations v1.0.0

**Release Date:** 2024-03-04
**Rollout:** 30% of users on Day 1, targeting 100% by Day 10

---

## What's New

### Smart Recommendations Engine
PurpleMerit is launching a new AI-powered recommendation system on the home feed. The engine uses collaborative filtering combined with a personalization model trained on anonymised user behaviour data to surface relevant products, content, and actions for each user.

### Key Changes
- **New Recommendation API** (`/api/v2/recommendations`): Replaces static featured items with dynamic, personalised content. Response times are expected to be slightly higher than the static endpoint due to real-time model inference.
- **Updated Home Feed UI**: Home screen now renders a "For You" recommendations carousel above the standard content grid.
- **Personalisation Model**: A new ML model (collaborative filtering + content-based hybrid) runs inference per user session. First-time inference for a user adds ~80–120ms to feed load time.
- **User Preference Syncing**: User activity signals (clicks, saves, purchases) are now fed back into the model in near-real-time to improve recommendations over time.

---

## Known Issues

| # | Issue | Severity | Status |
|---|-------|----------|--------|
| 1 | **Cold start for new users** — Users with fewer than 5 interactions receive generic/popular-item recommendations instead of personalised ones. Expected to resolve as users engage. | Medium | Known, accepted |
| 2 | **Higher memory usage** — The recommendation engine loads a ~45MB model shard into memory per app instance. Devices with < 2GB RAM may experience increased memory pressure. | Medium | Known, monitoring |
| 3 | **Android 11 rendering issue** — Carousel component has a known layout glitch on Android 11 (API level 30) with certain screen densities. Workaround in progress. | Low | In progress |
| 4 | **Preference migration** — Users who had manually set "hide recommendations" in old settings may need to re-apply the preference after update. | Low | Known, doc update pending |

---

## Rollout Plan

| Day | Coverage |
|-----|----------|
| Day 1 (Mar 4) | 30% of users (random cohort) |
| Day 3 (Mar 6) | 50% of users |
| Day 7 (Mar 10) | 100% of users |

Rollout can be paused or rolled back via feature flag `SMART_RECS_ENABLED` in the config service.

---

## Rollback Procedure

1. Set `SMART_RECS_ENABLED=false` in config service (takes effect within 2 minutes)
2. Old home feed static content automatically restored
3. `/api/v2/recommendations` falls back to `/api/v1/featured`
4. No database migration required — rollback is non-destructive

---

## Success Criteria (set by PM)

- D1 Retention ≥ 40% (pre-launch baseline: 41%)
- Crash rate < 1.5%
- API latency p95 < 300ms
- Feature funnel completion ≥ 30%
- Support ticket volume ≤ 120% of pre-launch baseline
