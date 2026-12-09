# Data dictionary

Event-level definitions (every `event_name` in `product_events.csv` and `ask_iris_events.csv`,
with its properties) live in [`data/event_taxonomy.csv`](../data/event_taxonomy.csv) — that file
*is* the event data dictionary and is designed to be imported straight into Amplitude's
event/property catalogue. This doc covers the other eight files, column by column.

## `data/users.csv` (100 rows)

| Column | Type | Description |
|---|---|---|
| `user_id` | string | Anonymised user identifier |
| `account_id` | string | FK → `accounts.csv` |
| `user_role` | enum | `owner` or `bookkeeper` |
| `customer_segment` | enum | `sole_trader`, `micro_business`, `small_business`, `growing_business`, `accountant_managed` |
| `industry` | string | One of 9 industries (see [personas doc](02_personas_and_behaviour.md)) |
| `employee_count` | int | 0 for sole traders; correlated with segment |
| `accounting_experience` | enum | `novice`, `intermediate`, `advanced`, `uses_bookkeeper` |
| `myob_tenure_months` | int | 0 for in-window signups |
| `subscription_tier` | enum | `Solo`, `Lite`, `Pro`, `Premier` |
| `ai_familiarity` | enum | `low`, `medium`, `high` |
| `baseline_engagement` | enum | `low`, `medium`, `high` — core MYOB engagement level |
| `primary_jtbd` | string | Dominant job-to-be-done |
| `behaviour_archetype` | enum | One of 7 archetypes — drives all downstream event generation |
| `ask_iris_adoption_propensity` | float 0-1 | Latent variable; not a label a real user would self-report |
| `is_new_signup` | bool | True for the ~20 users who signed up inside the 90-day window |
| `signup_date` | date | MYOB account signup date |
| `device_primary` | enum | `desktop`, `mobile`, `tablet` |
| `region` / `timezone` | string | `AU` / `Australia/Sydney` for all rows (single-region simulation) |
| `weekend_worker` | bool | Shifts session timing toward weekends (sole traders/micro businesses) |

## `data/accounts.csv` (90 rows)

| Column | Type | Description |
|---|---|---|
| `account_id` | string | Primary key |
| `business_name` | string | Synthetic business name, not a real entity |
| `industry`, `customer_segment`, `subscription_tier`, `employee_count` | — | Mirrors the owning user's attributes |
| `uses_external_accountant` | bool | True if the account has an invited bookkeeper user |
| `primary_region` | string | `AU` |

## `data/ask_iris_events.csv`

Columns beyond the ones shared with every event (`event_id`, `conversation_id`, `query_id`,
`user_id`, `account_id`, `session_id`, `event_name`, `event_timestamp`) — most are populated only
on the event types where they're meaningful (e.g. token/cost fields only on
`ask_iris_response_generated`):

`query_category`, `query_intent`, `query_complexity`, `user_persona` (behaviour archetype),
`business_segment`, `entry_point` (`top_nav_ask_iris` / `dashboard_suggestion` /
`help_search_redirect`, or `follow_up` for turn 2+), `product_context`, `feature_context`,
`query_length` (chars), `response_length` (chars), `query_text`, `response_text`, `model_name`,
`model_version`, `model_latency_ms`, `time_to_first_token_ms`, `input_tokens`, `output_tokens`,
`total_tokens`, `estimated_inference_cost_usd`, `response_confidence` (0-1),
`clarification_required` (bool), `clarification_count`, `response_status`
(`answered`/`refused`/`error`/`timeout`/`low_confidence`/`unanswered`), `error_type`,
`user_feedback` (1-5 rating, only on `ask_iris_response_rated`), `data_sources_referenced`
(`;`-joined list), `recommended_action`, `action_taken` (bool), `task_completion_status`
(`completed`/`attempted`/`not_taken`/`not_applicable`), `user_goal_achieved` (bool),
`device_type`, `turn_number`.

`query_text` / `response_text` are fabricated conversation text (present on
`ask_iris_query_submitted`, `ask_iris_clarification_requested`/`_provided`,
`ask_iris_follow_up_submitted`, and `ask_iris_response_generated` — empty elsewhere). MYOB hasn't
published real Ask Iris transcripts, so this isn't real user data; it's grounded in the verified
facts in [01_research_summary.md](01_research_summary.md) plus a hands-on session using Ask Iris
in a live MYOB Business file (see research summary section 2.2) to copy its real response style,
refusal wording, and report/help-article link patterns. See `CATEGORY_QA` in
`scripts/generate_dataset.py` for the template bank.

## `data/ask_iris_evaluations.csv`

| Column | Type | Description |
|---|---|---|
| `eval_id` | string | Primary key |
| `query_id`, `conversation_id`, `user_id` | string | FKs |
| `evaluator_type` | enum | `automated` (100% of queries) or `human` (~12% stratified sample) |
| `query_category` | string | Denormalised for easy slicing |
| `accuracy_score` … `personalisation_score` | float 0-1 | See [AI quality framework](04_ai_quality_framework.md) |
| `policy_compliance_pass`, `safety_pass`, `task_success` | bool | Pass/fail dimensions |
| `hallucination_flag` | bool / blank | Only ever set (true or false) on `human` rows; blank on `automated` rows |

## `data/ask_iris_costs.csv`

| Column | Type | Description |
|---|---|---|
| `query_id`, `conversation_id`, `user_id` | string | FKs |
| `model_name`, `query_category` | string | For cost-by-model / cost-by-category cuts |
| `input_tokens`, `output_tokens`, `total_tokens` | int | |
| `input_cost_usd`, `output_cost_usd`, `retrieval_cost_usd`, `tool_execution_cost_usd`, `infra_overhead_cost_usd` | float | Cost components — see [cost model](05_query_taxonomy_and_cost_model.md) |
| `total_interaction_cost_usd` | float | Sum of the five components above (validated to reconcile exactly) |
| `task_completion_status` | string | Join key for cost-per-successful-outcome analysis |

## `data/conversations.csv`

| Column | Type | Description |
|---|---|---|
| `conversation_id`, `user_id`, `account_id` | string | Keys |
| `start_timestamp`, `end_timestamp` | datetime | |
| `turn_count` | int | Number of query turns in the conversation (max 4) |
| `primary_query_category` | string | Category of the first query |
| `categories_covered` | string | `;`-joined distinct categories across all turns |
| `outcome` | enum | `activated_task_success`, `answered_no_action`, `clarification_abandoned`, `error_abandoned`, `low_confidence`, `unanswered` |
| `total_tokens`, `total_cost_usd` | — | Summed across all turns in the conversation |
| `contains_negative_feedback`, `contains_positive_feedback` | bool | |
| `led_to_product_action` | bool | True if a *hard* recommended action was confirmed completed |
| `entry_point` | string | How the conversation started |

## `data/user_cohorts.csv`

| Column | Type | Description |
|---|---|---|
| `user_id`, `account_id`, `behaviour_archetype` | — | Keys / label |
| `discovered_ask_iris` | bool | Ever viewed or opened Ask Iris |
| `first_open_date`, `first_query_date` | datetime | |
| `activated`, `activation_date`, `days_to_activation`, `interactions_before_activation`, `activation_journey_type` | — | See [activation definition](06_adoption_activation_retention.md) |
| `d1_retained` … `d90_retained` | bool | Returned within N days of first query |
| `d1_censored` … `d90_censored` | bool | True if the window extends past the observation end date (yesterday, by default — see [08_qa_validation.md](08_qa_validation.md)) |
| `total_queries_90d`, `total_conversations_90d`, `total_product_events_90d` | int | |
| `pre_iris_product_event_rate`, `post_iris_product_event_rate` | float | Product events per active day, before vs. after first Ask Iris use |
| `engagement_lift_pct` | float | % change, post vs. pre (brief §9's "does Ask Iris drive broader engagement" question, made directly computable — correlational, not causal; see caveat in that doc) |
| `last_active_date` | date | |
| `churned_flag` | bool | No activity in the final 20 days of the window |
| `reactivated_flag` | bool | Had a ≥20-day gap followed by renewed activity before the window ended |
