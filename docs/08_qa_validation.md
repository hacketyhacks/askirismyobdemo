# QA and validation

`scripts/validate_dataset.py` runs 30 automated checks against the generated CSVs and exits
non-zero if any fail. Run it after every `generate_dataset.py` run:

```sh
python scripts/generate_dataset.py
python scripts/validate_dataset.py
```

## What it checks, mapped to brief §15's checklist

| Brief question | How it's checked |
|---|---|
| ~100 distinct users? | Row/uniqueness check on `users.csv` |
| 90-day coverage? | All event timestamps fall within the generated window (90 days ending yesterday by default, or `--end-date` if pinned — `validate_dataset.py` computes the same window `generate_dataset.py` used, rather than a hardcoded date) |
| Sufficient event volume? | Total Layer A + B events checked against the 25k–65k band |
| IDs consistent? | Every FK (`user_id`, `account_id`, `query_id`, `conversation_id`) in every child table resolves to its parent table |
| Event sequences logically coherent? | For each dependency pair (e.g. `invoice_sent` requires a prior `invoice_created`, `bank_reconciliation_completed` requires prior `bank_transaction_imported`/`matched`), no user has the dependent event before its dependency — enforced at generation time (`EVENT_DEPENDENCIES`, `ProductEventSink.emit`) and re-verified by the validator |
| Query categories diverse? | ≥8 distinct categories observed (10 real + `out_of_scope`) |
| AI quality dimensions independent? | By construction — each of the ten scores in `ask_iris_evaluations.csv` is sampled with its own noise term, not derived from the others (see [AI quality framework](04_ai_quality_framework.md)) |
| Token costs reconcile with estimated costs? | `input_cost_usd + output_cost_usd` checked against the event-level `estimated_inference_cost_usd`, and all five cost components checked against `total_interaction_cost_usd`, to the cent |
| Activation/retention reproducible? | `user_cohorts.csv` is generated *from* the raw event tables, not sampled independently; validator re-checks `activation_date >= first_query_date` and that every activated user has a non-null activation date |
| Cohort patterns realistic? | Spot-checked manually (not an automated assertion) — see the archetype-level activation/retention table below |
| Event taxonomy complete? | Every `event_name` appearing in `product_events.csv`/`ask_iris_events.csv` has a matching row in `event_taxonomy.csv` |

## Manual realism spot-check (from the seed-42 run committed to this repo)

| Behaviour archetype | n | Activated | D30 retained | D90 retained |
|---|---|---|---|---|
| `core_user_ai_skeptic` | 16 | 0% | 0% | 0% |
| `deep_workflow_user` | 17 | 94% | 94% | 94% |
| `discover_and_convert` | 16 | 88% | 88% | 88% |
| `dormant_low_engagement` | 8 | 0% | 25% | 25% |
| `late_bloomer` | 8 | 50% | 75% | 75% |
| `one_and_done` | 15 | 7% | 0% | 0% |
| `shallow_repeat` | 20 | 40% | 95% | 95% |

This is the shape the brief asks for: retention and activation are *not* the same curve
(`shallow_repeat` retains like a power user but activates like a middling one), and both track
the archetype's designed behaviour rather than a flat, arbitrary rate.

## Known limitations (documented, not hidden)

- The generator is a single-seeded, single-run simulation (seed 42 in
  `scripts/generate_dataset.py`). Re-running with a different seed will shift exact numbers while
  preserving the qualitative shape described above and in
  [docs/10_insights_and_hypotheses.md](10_insights_and_hypotheses.md).
- `data_sources_referenced` and the ten evaluation dimensions are synthetic placeholders for
  "what a real instrumentation + evaluation pipeline would log," not measurements of the actual
  MYOB Ask Iris product (see [research summary §3](01_research_summary.md)).
- `query_text`/`response_text` (the conversation text in `ask_iris_events.csv`) are fabricated,
  not real MYOB transcripts. They're grounded in verified product facts and a hands-on session
  using Ask Iris in a live MYOB Business file (research summary §2.2) to copy its real response
  style and refusal wording, but they are still generated text, not logged user data.
- The dataset's date window is intentionally *not* fixed to a specific calendar range — it
  defaults to the 90 days ending yesterday, so re-generating on a different day shifts every
  timestamp forward. The seed-42 spot-check numbers below are unaffected by this (the RNG draw
  order depends on day-offsets-within-the-window, not on calendar dates), but a byte-for-byte diff
  against a previously-generated CSV requires pinning `--end-date` to the same value on both runs.
- A small number of same-day two-session users initially produced out-of-order dependency
  events (random per-session timestamps weren't chronologically sorted); this was a real bug,
  fixed at generation time (sessions on the same day are now timestamp-sorted before emission,
  and a post-generation repair pass nudges any residual straggler from the Ask-Iris → product
  event linkage) — not something papered over after the fact. The validator's dependency-ordering
  checks all pass on the committed dataset.
