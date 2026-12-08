# Amplitude setup and analysis guide

## Two different Amplitude surfaces — pick the right one

Amplitude has **two** relevant ways to get AI data in, and they're for different jobs:

1. **Batch Event Upload API** (`https://api2.amplitude.com/batch`) — the classic event-ingestion
   API. This is the right tool for **backfilling a historical dataset**, which is what this repo
   has. `scripts/amplitude_upload.py` uses this.
2. **Amplitude Agent Analytics SDK** — a newer SDK that wraps a *live* LLM client call
   (OpenAI/Anthropic/Gemini/Bedrock) as it happens, auto-computing cost from token counts and
   grouping turns into sessions with 40+ built-in properties. This is what MYOB would wire into
   the **real** Ask Iris backend going forward — it is not a bulk-CSV-import tool, so it isn't
   used here, but is worth planning for post-interview.
   ([Agent Analytics setup](https://amplitude.com/docs/amplitude-ai/agent-analytics/setup))

This dataset is uploaded as **ordinary Amplitude events** with a rich, custom property schema —
Layer A and Layer B are both just events, joined by shared IDs. You get funnels, retention,
cohorts and segmentation natively; you get Agent-Analytics-specific session scoring UI only if
you later move to the live SDK.

## Import steps

1. **Create/choose a project**, grab its **API key** (Settings → Projects). Only the write-side
   API key is needed for `/batch`; never the secret key (that's for the Export API, read-only).
2. **Test first.** Amplitude's own guidance: import a few days into a test project before doing
   the full backfill — there's no undo. Run:
   ```sh
   python scripts/amplitude_upload.py --dry-run --limit 20
   ```
   to inspect the exact payload shape with zero network calls, then:
   ```sh
   AMPLITUDE_API_KEY=your_test_project_key python scripts/amplitude_upload.py --limit 500
   ```
   against a scratch project before running the full, unlimited upload.
3. **Full backfill:**
   ```sh
   AMPLITUDE_API_KEY=your_project_key python scripts/amplitude_upload.py
   ```
   (`--eu` if your project is EU-residency.) This uploads `product_events.csv` and
   `ask_iris_events.csv` as Amplitude events, batched at ≤2,000 events/request (the API's limit),
   with `insert_id` set to each row's `event_id` so a retried batch can't double-count.
4. **`ask_iris_evaluations.csv`, `ask_iris_costs.csv`, `conversations.csv`, and
   `user_cohorts.csv` are not uploaded as events.** They're reference/rollup tables meant for
   joins in a notebook, warehouse, or Amplitude's CSV-upload-as-cohort feature — treating a
   quality score or a derived retention flag as a Stream event would double-count and pollute
   funnels built on the raw event stream.

## Field mapping

| CSV column | Amplitude field |
|---|---|
| `user_id` | `user_id` |
| `event_name` | `event_type` |
| `event_timestamp` (ISO 8601) | `time` (converted to epoch ms) |
| every other event column | `event_properties.<column>` |
| `users.csv` attributes (segment, tier, archetype, etc.), joined by `user_id` | `user_properties.*` on every event |
| `event_id` | `insert_id` (deduplication) |

## Native vs. custom vs. calculated vs. unsupported (brief §12 requirement)

| Capability | Status |
|---|---|
| Basic event/property exploration, segmentation | **Native** — works immediately once imported |
| Funnels (e.g. `ask_iris_entry_point_viewed` → `opened` → `query_submitted` → `response_generated`) | **Native** |
| Retention charts (N-day, bracket) | **Native**, but see caveat below — Amplitude computes its own retention from raw events, which may not exactly equal `user_cohorts.csv`'s `d{n}_retained` (that file encodes the brief's specific right-censoring-aware definition; Amplitude's built-in retention chart uses its own return-event definition) |
| Behavioural cohorts (e.g. "users who got `response_status=low_confidence` and never returned") | **Native**, via Amplitude's cohort builder on event properties |
| User segmentation by `customer_segment`, `subscription_tier`, `behaviour_archetype`, etc. | **Native**, via `user_properties` |
| Conversation-level analysis (reconstructing a multi-turn chat) | **Custom** — doable via `conversation_id` grouping in Amplitude's event segmentation / a saved query, or by analysing `conversations.csv` directly outside Amplitude; Amplitude has no first-class "conversation" object for Batch-API-imported data (that's an Agent-Analytics-SDK-only concept) |
| Cost per interaction (`estimated_inference_cost_usd` on `ask_iris_response_generated`) | **Native as a property**, chartable directly; cost *trends* and *averages* work natively |
| Cost per successful outcome (brief §7's key distinction) | **Calculated** — requires joining `ask_iris_costs.csv`'s `task_completion_status` against cost, which Amplitude's UI alone won't do; use a notebook/warehouse pull, or Amplitude's formula/computed-property features if your plan includes them |
| The ten independent AI-quality dimensions | **Custom properties only** if pushed as event properties (not done here, to avoid event bloat) — `ask_iris_evaluations.csv` is designed for external BI/notebook analysis, not native Amplitude charting, because none of these scores are on the event stream itself |
| Activation (this project's specific definition) | **Calculated** — it's a cross-event, cross-layer join (`user_cohorts.csv` does this offline); Amplitude's own "Activation" templates define it differently (typically N uses of a feature) and would need a custom computed cohort to match |
| True agent-session scoring UI (Agent Analytics' native conversation/session scoring surface) | **Not supported** for Batch-API-imported historical data — that UI is only available through the live Agent Analytics SDK |

## Recommended charts, funnels, cohorts, and dashboards (brief §13)

**Funnels**
1. Discovery → Activation: `ask_iris_entry_point_viewed` → `ask_iris_opened` → `ask_iris_query_submitted` → `ask_iris_action_completed`, split by `customer_segment`.
2. Clarification funnel: `ask_iris_clarification_requested` → `ask_iris_clarification_provided` vs. `ask_iris_session_abandoned`, split by `behaviour_archetype` / `user_persona`.
3. Query-to-action: `ask_iris_response_generated` → `ask_iris_action_recommended` → `ask_iris_action_started` → `ask_iris_action_completed`, split by `query_category`.

**Retention charts**
4. N-day retention anchored on `ask_iris_query_submitted` (first occurrence), compared across `behaviour_archetype`.
5. Core-product retention (`login`) compared for Ask-Iris adopters vs. non-adopters (two saved cohorts).

**Cohorts**
6. "Activated" vs. "Shallow repeat" vs. "One-and-done" vs. "Never discovered" (recreate the four groups from `user_cohorts.csv` as Amplitude behavioural cohorts on the raw events, as a cross-check against the offline-computed version).
7. "Negative-feedback-then-churned" — users with `ask_iris_negative_feedback` and no further `ask_iris_opened` in the following 14 days.

**Dashboards**
8. **Ask Iris health:** entry→activation funnel, response_status distribution, avg `model_latency_ms` and `estimated_inference_cost_usd` by `query_category`, feedback ratio.
9. **AI economics:** cost by `query_category` and `model_name`, cost trend over the 90 days, (via external join) cost-per-successful-outcome by category.
10. **Cross-product impact:** Ask-Iris-adopter vs. non-adopter core product engagement (sessions/week, workflow completions), pre/post `first_query_date` engagement lift (mirrors `user_cohorts.csv`'s `engagement_lift_pct`, cross-checked against Amplitude's own event counts).
