# Event taxonomy

Full per-event definitions and properties are in [`data/event_taxonomy.csv`](../data/event_taxonomy.csv)
(one row per event name — this is the file to import into Amplitude's event/property catalogue
or to hand a teammate as the data dictionary for events). This doc explains the *structure*
behind that file.

## Layer A — core MYOB product events (`data/product_events.csv`)

Normal MYOB Business usage, independent of Ask Iris:

- **Acquisition/onboarding** (only for the ~20 users who sign up inside the window):
  `account_created`, `onboarding_started`, `onboarding_completed`, `business_profile_completed`,
  `first_invoice_created`, `first_bank_account_connected`
- **Engagement:** `login`, `session_started`, `session_ended`, `navigation_viewed`,
  `dashboard_viewed`, `search_performed`
- **Core workflows:** `invoice_created`, `invoice_sent`, `invoice_viewed`, `payment_received`,
  `quote_created`, `quote_converted_to_invoice`, `bill_created`, `bill_paid`,
  `bank_transaction_imported`, `bank_transaction_matched`, `bank_reconciliation_completed`,
  `expense_recorded`, `payroll_run_started`, `payroll_run_completed`, `report_generated`,
  `tax_report_viewed`, `bas_prepared` (reflects MYOB's published "AI BAS data preparation"
  capability — see [research summary](01_research_summary.md))

Common properties: `user_id`, `account_id`, `session_id`, `event_timestamp`, `product_area`,
`feature_name`, `workflow_name`, `device_type`, `subscription_tier`, `customer_segment`,
`success_status`, `duration_seconds`, `source_channel`.

## Layer B — Ask Iris events (`data/ask_iris_events.csv`)

Covers the full interaction lifecycle, connected by `conversation_id` (one per chat session with
Ask Iris) and `query_id` (one per user question within a conversation), so a single conversation
can be reconstructed turn by turn.

- **Discovery/adoption:** `ask_iris_entry_point_viewed`, `ask_iris_opened`, `ask_iris_first_use`,
  `ask_iris_suggestion_clicked`
- **Interaction:** `ask_iris_query_submitted`, `ask_iris_clarification_requested`,
  `ask_iris_clarification_provided`, `ask_iris_response_generated`, `ask_iris_response_viewed`,
  `ask_iris_follow_up_submitted`
- **Evaluation (user-visible):** `ask_iris_response_rated`, `ask_iris_positive_feedback`,
  `ask_iris_negative_feedback`, `ask_iris_response_copied`
- **Failure/abandonment:** `ask_iris_error`, `ask_iris_timeout`, `ask_iris_low_confidence`,
  `ask_iris_unanswered_query`, `ask_iris_session_abandoned`
- **Action bridge to Layer A:** `ask_iris_action_recommended`, `ask_iris_action_started`,
  `ask_iris_action_completed` — because Ask Iris is read-only in production today (see research
  summary §2.1), these events track MYOB's *recommend → user does it themselves* pattern, reusing
  the same `nextStep` vocabulary as this repo's stand-in server
  ([`src/iris.js`](../src/iris.js)): `open_profit_and_loss`, `send_invoice_reminders`,
  `open_payroll_report`, `open_bas_report`, `start_bank_reconciliation`,
  `review_overdue_invoices`, `connect_bank_account`, `open_help_article`.

Two things are **deliberately not raw events**, to keep the event stream analysis-ready rather
than noisy:
- **Retention states** (`ask_iris_returned` / `ask_iris_repeat_usage` / `ask_iris_inactive` in
  the original brief) are *derived*, computed from timestamps in `data/user_cohorts.csv`, not
  emitted as events — Amplitude computes retention from raw session events natively, so a
  parallel "I returned" event would just be redundant signal.
- **Hallucination flags** are an evaluation-layer judgement (see
  [AI quality framework](04_ai_quality_framework.md)), not something an end user generates, so
  they live in `data/ask_iris_evaluations.csv`, not in the event stream.

### Key properties on Ask Iris events

`query_id`, `conversation_id`, `turn_number`, `user_id`, `account_id`, `session_id`,
`event_timestamp`, `query_category`, `query_intent`, `query_complexity`, `user_persona`
(=behaviour archetype), `business_segment`, `entry_point`, `product_context`, `feature_context`,
`query_length`, `response_length`, `model_name`, `model_version`, `model_latency_ms`,
`time_to_first_token_ms`, `input_tokens`, `output_tokens`, `total_tokens`,
`estimated_inference_cost_usd`, `response_confidence`, `clarification_required`,
`clarification_count`, `response_status`, `error_type`, `user_feedback`,
`data_sources_referenced`, `recommended_action`, `action_taken`, `task_completion_status`,
`user_goal_achieved`.

## Why two layers, one taxonomy

Every Ask Iris conversation that recommends an action carries the *exact* `recommended_action`
string that, if the user follows through, shows up as a Layer A product event within the same
account shortly after. That shared vocabulary is what makes §9 of the brief (Ask Iris's
downstream impact on core MYOB engagement) analysable as a join between the two CSVs instead of a
hand-wave.
