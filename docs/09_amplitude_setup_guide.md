# Amplitude setup and analysis guide

## Three ways to get this data into Amplitude — pick the right one

Amplitude has **three** relevant ingestion paths, and they're for different jobs:

1. **Batch Event Upload API** (`https://api2.amplitude.com/batch`) — the classic event-ingestion
   API. This is the right tool for **backfilling a historical dataset** of ordinary product/AI
   events, which is most of what this repo has. `scripts/amplitude_upload.py` (Layer A + B events)
   and `scripts/amplitude_upload_reference.py` (evaluations/costs/conversations/cohorts, via
   distinct `ai_*_recorded` event types plus the Identify API for user properties) both use this.
2. **Amplitude Agent Analytics SDK** — a newer SDK that wraps a *live* LLM client call
   (OpenAI/Anthropic/Gemini/Bedrock) as it happens, auto-computing cost from token counts and
   grouping turns into sessions with 40+ built-in properties. This is what MYOB would wire into
   the **real** Ask Iris backend going forward.
   ([Agent Analytics setup](https://amplitude.com/docs/amplitude-ai/agent-analytics/setup))
3. **Agent Analytics' own event schema, sent by hand** — Agent Analytics (the Monitor / Sessions /
   Evaluators product) only recognizes its own `[Agent] ...` event taxonomy
   ([taxonomy reference](https://amplitude.com/docs/amplitude-ai/agent-analytics/taxonomy)).
   Amplitude's FAQ confirms these events don't have to come from the live SDK — you can emit them
   yourself via `track()` or a direct HTTP POST to `https://api2.amplitude.com/2/httpapi` (**not**
   `/batch`), and Amplitude sessionizes and enriches them identically. `scripts/agent_analytics_upload.py`
   does this: it maps `ask_iris_query_submitted`/`response_generated`/`response_rated` and
   `action_started`+`action_completed` pairs, plus one `[Agent] Session End` per row of
   `conversations.csv`, into `[Agent] User Message` / `AI Response` / `Score` / `Tool Call` /
   `Session End` events. This was validated against a live project — Amplitude correctly
   recognized the backfilled events as agent sessions (see caveats below).

Most of this dataset is uploaded as **ordinary Amplitude events** with a rich, custom property
schema — Layer A and Layer B are both just events, joined by shared IDs. You get funnels,
retention, cohorts and segmentation natively. Agent-Analytics-specific session scoring UI
(Monitor/Sessions/Evaluators) needs path 3 above — it's a genuinely separate taxonomy, not
something the `/batch`-uploaded events feed into.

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
   `user_cohorts.csv` are not uploaded via `amplitude_upload.py`.** Raw-events treatment would
   double-count and pollute funnels built on the Layer A/B event stream. Instead:
   ```sh
   python scripts/amplitude_upload_reference.py --dry-run --limit 5   # validate shape first
   AMPLITUDE_API_KEY=your_project_key python scripts/amplitude_upload_reference.py
   ```
   `user_cohorts.csv` goes in via the **Identify API** (`/identify`) as user properties — no
   events emitted, just enriches every user's profile (activation flag, retention flags,
   archetype, engagement lift, etc.) for segmentation/filtering anywhere in Amplitude.
   `ask_iris_evaluations.csv`, `ask_iris_costs.csv`, and `conversations.csv` go in as three
   distinct event types — `ai_evaluation_recorded`, `ai_cost_recorded`, `ai_conversation_summary`
   — timestamped via a join back to the raw event stream (`query_id`/`conversation_id`). Being
   distinct event *types* from the Layer A/B interaction stream, they won't appear in or pollute
   funnels/retention built on product/Ask-Iris events unless deliberately selected — but they're
   now chartable (e.g. average `accuracy_score` or `total_interaction_cost_usd` by category) and
   joinable back to the raw stream the same way a SQL join would be.
5. **Agent Analytics backfill (optional, separate product surface):**
   ```sh
   python scripts/agent_analytics_upload.py --dry-run --limit 20
   AMPLITUDE_API_KEY=your_project_key python scripts/agent_analytics_upload.py
   ```
   Populates Agent Analytics' Monitor/Sessions/Evaluators views (path 3 above). Three caveats,
   all inherent to this being a *historical backfill* of a product built for *live* data:
   - **Conversation text is fabricated, not a real MYOB transcript** — MYOB hasn't published real
     Ask Iris conversations, so `ask_iris_events.csv`'s `query_text`/`response_text` columns (used
     for the `$llm_message` field here) are generated. They're grounded in two things: the
     verified facts in [docs/01_research_summary.md](01_research_summary.md), and a hands-on
     session actually using Ask Iris in a live MYOB Business file (see research summary section
     2.2) to capture its real response style, refusal wording, and report/help-article link
     patterns. So it reads like Ask Iris — specific figures, "Open [X] Report >" links, the same
     refusal phrasing observed live for out-of-scope requests — but an LLM-as-judge evaluator
     configured in Amplitude is still judging fabricated text, not a real conversation. Fine for
     exploring the UI/workflow; say so before presenting a resulting "quality score" as if it
     reflects real conversations.
   - **Evaluators don't score retroactively.** After backfilling, go to
     **Agent Analytics → Evaluators → Runs** and trigger a run against the uploaded sessions —
     it won't happen automatically.
   - **Session visibility is capped by your plan's lookback window** (14 days on entry-level
     plans). `generate_dataset.py` defaults its 90-day window to end *yesterday* (pass
     `--end-date YYYY-MM-DD` to override), specifically so the whole 14-day lookback falls inside
     the dataset's most recent days and stays within reach of an entry-level plan's Sessions view.
     Validated live: of 963 conversations, only the ~119 within the last 14 days of a 90-day
     window ending in the past were browsable in **Sessions**; older ones are ingested (and may
     still feed Monitor-level aggregates, which typically use longer standard event retention) but
     are individually locked behind an upgrade.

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
| Conversation-level analysis (reconstructing a multi-turn chat) | **Custom** via `conversation_id` grouping in Amplitude's event segmentation / a saved query on the `/batch`-uploaded events, or by analysing `conversations.csv` directly outside Amplitude. **Native-ish** via Agent Analytics Sessions (`scripts/agent_analytics_upload.py`) — a real first-class "conversation" object, but only for conversations within the plan's lookback window (14 days on entry plans) |
| Cost per interaction (`estimated_inference_cost_usd` on `ask_iris_response_generated`) | **Native as a property**, chartable directly; cost *trends* and *averages* work natively |
| Cost per successful outcome (brief §7's key distinction) | **Calculated** — requires joining `ask_iris_costs.csv`'s `task_completion_status` against cost, which Amplitude's UI alone won't do; use a notebook/warehouse pull, or Amplitude's formula/computed-property features if your plan includes them |
| The ten independent AI-quality dimensions | **Native as event properties** via `scripts/amplitude_upload_reference.py`'s `ai_evaluation_recorded` events (chartable/filterable directly), or external BI/notebook analysis on `ask_iris_evaluations.csv` directly if you'd rather keep them off the event stream entirely |
| Activation (this project's specific definition) | **Calculated**, but now also **pushed as a user property** (`activated`, `activation_date`, etc. via `amplitude_upload_reference.py`'s Identify call) — it's a cross-event, cross-layer join done offline in `user_cohorts.csv`; Amplitude's own "Activation" templates define it differently (typically N uses of a feature) and would need a custom computed cohort to match from raw events alone |
| True agent-session scoring UI (Agent Analytics' Monitor/Sessions/Evaluators) | **Supported via hand-built `[Agent] ...` events** (`scripts/agent_analytics_upload.py`), validated against a live project — not an SDK-only concept after all, per Amplitude's own FAQ. Caveats: conversation text is fabricated (grounded in hands-on product testing, not a real transcript — see section 5 above), evaluators must be run manually (no retroactive auto-scoring), and Sessions browsing is capped by the plan's lookback window (14 days on entry plans, mitigated by defaulting the dataset's window to end yesterday) |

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
