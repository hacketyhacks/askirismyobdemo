# Adoption, activation, and retention definitions

All figures below are reproducible directly from `data/ask_iris_events.csv` and
`data/product_events.csv`; `data/user_cohorts.csv` is a **derived** table (computed by
`scripts/generate_dataset.py`, re-checked by `scripts/validate_dataset.py`), not an independent
source of truth.

## Adoption funnel

`ask_iris_entry_point_viewed` → `ask_iris_opened` → `ask_iris_query_submitted` (first use), each a
strict subset of the previous. Reportable by `customer_segment`, `subscription_tier`,
`myob_tenure_months`, `industry`, and `baseline_engagement`, since those are all `users.csv`
attributes joinable onto any Ask Iris event by `user_id`.

## Activation — a deliberately non-trivial definition

The brief explicitly warns against defining activation as "opened Ask Iris" or "sent one query" —
those are exposure, not value. This dataset defines:

> **Activated** = within a single conversation, the user received a response with
> `response_status = answered` **and** `task_completion_status = completed`, **and**, where a
> `recommended_action` was given, the matching Layer A product event (e.g.
> `bank_reconciliation_completed` after `recommended_action = start_bank_reconciliation`) occurs
> for the same `account_id` within 48 hours. In other words: Ask Iris gave a real answer, the
> user's own evaluation says the task succeeded, *and* (where applicable) MYOB's product data
> confirms they actually went and did the thing.

This is why `ask_iris_action_completed` and the Layer A events it maps to share vocabulary (see
[event taxonomy](03_event_taxonomy.md)) — activation is a cross-layer join, not a single-event
flag.

`user_cohorts.csv` carries: `activated` (bool), `activation_date`, `days_to_activation`,
`interactions_before_activation`, and `activation_journey_type` (one of: `fast_single_query`,
`clarification_then_success`, `multi_session_before_success`, `never_activated`).

Journeys explicitly represented in the data (brief §8):
1. Opens Ask Iris, poor answer, never returns → `one_and_done` archetype, `activated=false`.
2. Simple question, useful answer, returns → `shallow_repeat` (returns, but many never activate on
   the stricter definition above because they never attempt a recommended action).
3. Complex question → clarification → eventual task completion → `activation_journey_type =
   clarification_then_success`.
4. Repeated use, never completes a meaningful task → `shallow_repeat`, `activated=false` despite
   high `total_queries_90d`.
5. Valuable workflow completion → habitual use → `deep_workflow_user`, `activated=true`, strong
   D30/D60 retention.

## Retention

D1 / D7 / D14 / D30 / D60 / D90, each computed from the actual gap between `first_query_date` and
the user's next Ask Iris session, **not** an assigned probability — so retention is a real,
re-derivable property of the timestamps, not a label. Each window carries a matching
`d{n}_censored` flag: if `first_query_date + n days` falls after the observation window's end
(yesterday, by default — see [docs/08_qa_validation.md](08_qa_validation.md) on the dynamic date
window), that user-window is marked censored rather than "not retained," per the brief's
requirement to handle right-censoring correctly (this mainly affects D30/D60/D90 for the
`late_bloomer` archetype and anyone who discovered Ask Iris in the last ~1–3 months of the
window).

Retention is modelled to track realised value, not an arbitrary curve: `deep_workflow_user` and
`discover_and_convert` (the archetypes with high `task_success` rates) show materially higher
D30/D90 retention than `one_and_done` or `shallow_repeat` — because retention is generated from
the same underlying session-timestamp logic as every other event, not assigned independently.
