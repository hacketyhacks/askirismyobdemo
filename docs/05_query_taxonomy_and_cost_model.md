# Query taxonomy and AI cost model

## Query taxonomy

Built from MYOB's own published example questions (see
[research summary §2](01_research_summary.md)) plus standard SMB-assistant use cases, refined
into 10 categories. Each has different frequency, complexity, token/cost/latency profile, and
success likelihood — `query_category` is the single most important segmentation key in the
dataset.

| Category | Example (from MYOB or close analogue) | Relative frequency | Complexity | Clarification likelihood | Success likelihood |
|---|---|---|---|---|---|
| `product_navigation` | "How do I set up online payments?" | High | Low | Low | High |
| `accounting_education` | "What's the difference between cash and accrual accounting?" | Medium | Low | Low | High |
| `troubleshooting` | "Why isn't my bank feed updating?" | Medium | Medium | Medium | Medium |
| `transaction_management` | "Help me categorise this transaction" | Medium | Medium | Medium | Medium |
| `invoicing` | "How do I create and send an invoice?" | High | Low | Low | High |
| `payroll` | "How do I fix a payroll overpayment?" | Low | High | High | Medium |
| `reporting_insights` | "What was my total income last month?" / "How's my cash flow looking?" | High | Medium | Low | High |
| `tax_compliance_gst_bas` | "What is BAS and when do I need to lodge it?" | Medium | Medium | Medium | Medium |
| `workflow_assistance` | "Help me invite my accountant to work on my books" / reconciliation help | Low | Medium | High | Medium |
| `business_advisory` | "Why has my cash flow declined?" / "Am I in a position to hire?" | Low | High | High | Low |

General relationship modelled: **simple navigation/education queries are cheap, fast, and
accurate; complex advisory/payroll queries cost more tokens, take longer, need more clarification,
and succeed less often** — this is the central "cost vs. outcome" tension the brief asks the
dataset to support (§7).

## Cost model — explicit assumptions

MYOB does not publish Ask Iris's model or infrastructure. These figures are **illustrative**,
loosely anchored to plausible 2025–2026 hosted-LLM pricing, and exist purely so the dataset can
support unit-economics analysis:

| Model | Used for | Input $/1K tokens | Output $/1K tokens |
|---|---|---|---|
| `iris-core-lite` | Simple/navigation/education queries | $0.0015 | $0.0060 |
| `iris-core-pro` | Medium/complex troubleshooting, reporting, tax | $0.0040 | $0.0160 |
| `iris-core-advisory` | High-complexity advisory/payroll reasoning | $0.0080 | $0.0300 |

Additional per-query cost components in [`data/ask_iris_costs.csv`](../data/ask_iris_costs.csv):

- `retrieval_cost_usd` — cost of pulling the account's ledger/report data into context (modelled
  as a small flat-ish fee, slightly higher for report-heavy categories).
- `tool_execution_cost_usd` — only nonzero where the response required a structured lookup (e.g.
  pulling a specific report), modelled as near-zero for pure Q&A.
- `infra_overhead_cost_usd` — small fixed per-query platform overhead (logging, auth, routing).
- `total_interaction_cost_usd` = input + output + retrieval + tool + infra, and reconciles
  exactly against `input_tokens`/`output_tokens` × the rates above (validated in
  `scripts/validate_dataset.py`).

Core event properties (`input_tokens`, `output_tokens`, `total_tokens`,
`estimated_inference_cost_usd`) are also carried directly on `ask_iris_response_generated` in
`data/ask_iris_events.csv`, so basic cost analysis works natively in Amplitude without a join;
`data/ask_iris_costs.csv` is the fuller breakdown for offline economics modelling.

## Cost per interaction vs. cost per successful outcome

This is the distinction the brief asks to be made explicit (§7), and it's real in this dataset:
`business_advisory` queries cost roughly **4–5x** more per interaction than
`product_navigation` queries, but `product_navigation` has a much higher base rate of
`task_success=pass` *without* needing a follow-up — while a non-trivial share of advisory queries
that do succeed unlock materially more downstream product value (§9 / `user_cohorts.csv`). A
query category can therefore look worse on cost-per-interaction and better (or worse) on
cost-per-successful-outcome depending on which number you look at — `ask_iris_costs.csv` carries
`task_completion_status` precisely so both metrics can be computed and compared side by side.
