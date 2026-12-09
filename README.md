# Ask Iris MYOB demo

Two things live in this repo:

1. **`src/`** — a small Node stand-in server that behaves like MYOB's Ask Iris assistant for one
   live demo company, with a first Amplitude event wired up. Unchanged from before.
2. **`data/` + `docs/` + `scripts/`** — a full synthetic product-analytics simulation: ~100
   users, 90 days, dual-layer event taxonomy (core MYOB product + Ask Iris), an AI quality
   evaluation framework, a cost model, and Amplitude import tooling. Built for exploring Ask
   Iris as an Amplitude/Agent-Analytics case study, independent of the one-company live demo.

## 1. Ask Iris stand-in server

A small Node server that behaves like MYOB's Ask Iris assistant for testing analytics.
It answers questions from the David Mulhall Consulting demo file (1 Dec 2025 to 27 Nov 2026).

```sh
npm start
curl -s localhost:3000/api/iris/ask -H 'content-type: application/json' \
  -d '{"userId":"dave-demo-owner","question":"What is my net profit and margin?"}'
```

## 2. Synthetic analytics simulation

Start here: [`docs/01_research_summary.md`](docs/01_research_summary.md) — what's verified about
MYOB and Ask Iris vs. what's an explicit assumption, through to
[`docs/10_insights_and_hypotheses.md`](docs/10_insights_and_hypotheses.md) — the insights the data
is designed to surface.

| Doc | Covers |
|---|---|
| [01_research_summary.md](docs/01_research_summary.md) | MYOB & Ask Iris — verified facts vs. assumptions |
| [02_personas_and_behaviour.md](docs/02_personas_and_behaviour.md) | 100 users, 7 behavioural archetypes |
| [03_event_taxonomy.md](docs/03_event_taxonomy.md) | Layer A (core product) + Layer B (Ask Iris) events |
| [04_ai_quality_framework.md](docs/04_ai_quality_framework.md) | 10 independent AI quality dimensions |
| [05_query_taxonomy_and_cost_model.md](docs/05_query_taxonomy_and_cost_model.md) | Query categories, model/cost assumptions |
| [06_adoption_activation_retention.md](docs/06_adoption_activation_retention.md) | Funnel, activation definition, retention + censoring |
| [07_data_dictionary.md](docs/07_data_dictionary.md) | Column-by-column reference for every CSV |
| [08_qa_validation.md](docs/08_qa_validation.md) | What's automatically checked, and known limitations |
| [09_amplitude_setup_guide.md](docs/09_amplitude_setup_guide.md) | Import steps, field mapping, native vs. custom vs. unsupported, recommended charts |
| [10_insights_and_hypotheses.md](docs/10_insights_and_hypotheses.md) | 14 data-grounded product insights |

### Regenerate the dataset

```sh
python3 -m venv .venv && source .venv/bin/activate
pip install -r scripts/requirements.txt
python scripts/generate_dataset.py     # writes data/*.csv (seeded — reproducible for a given window)
python scripts/validate_dataset.py     # 30 automated QA checks, exits non-zero on failure
```

The 90-day window defaults to ending **yesterday** (so re-running today shifts it forward a day),
specifically so Amplitude Agent Analytics' 14-day Sessions lookback (on entry-level plans) always
has recent data to show. Pass `--end-date YYYY-MM-DD` to both scripts to pin a specific window
instead (byte-for-byte reproducible for that date) — the same date must be passed to both, since
`validate_dataset.py` checks timestamps against the same window `generate_dataset.py` used.

### Files produced in `data/`

`users.csv`, `accounts.csv`, `product_events.csv`, `ask_iris_events.csv`,
`ask_iris_evaluations.csv`, `ask_iris_costs.csv`, `conversations.csv`, `user_cohorts.csv`,
`event_taxonomy.csv` — see [the data dictionary](docs/07_data_dictionary.md) for every column.

### Import into Amplitude

```sh
# Layer A + B events (classic Batch Event Upload API)
python scripts/amplitude_upload.py --dry-run --limit 20      # inspect payloads, no network calls
AMPLITUDE_API_KEY=your_key python scripts/amplitude_upload.py --limit 500   # test project first
AMPLITUDE_API_KEY=your_key python scripts/amplitude_upload.py               # full backfill

# Evaluations/costs/conversations/cohorts (reference data -> events + user properties)
AMPLITUDE_API_KEY=your_key python scripts/amplitude_upload_reference.py

# Agent Analytics (Monitor/Sessions/Evaluators) -- separate "[Agent] ..." event schema
AMPLITUDE_API_KEY=your_key python scripts/agent_analytics_upload.py
```

Full walkthrough, field mapping, caveats (synthetic conversation text, 14-day Sessions lookback
on entry plans, evaluators don't score retroactively), and what's native vs. custom vs. unsupported
in Amplitude: [docs/09_amplitude_setup_guide.md](docs/09_amplitude_setup_guide.md).
