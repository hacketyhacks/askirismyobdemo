# Personas and behavioural model

100 synthetic users, observed over a 90-day window (ending yesterday by default — see
[08_qa_validation.md](08_qa_validation.md) on the dynamic date window), spread across ~90
business accounts (a handful of accounts have both an owner and a bookkeeper/accountant user,
reflecting MYOB's accountant-invite workflow).

## User attributes (`data/users.csv`)

| Attribute | Values / notes |
|---|---|
| `customer_segment` | `sole_trader`, `micro_business`, `small_business`, `growing_business`, `accountant_managed` |
| `industry` | Retail, Hospitality, Construction & Trades, Professional Services, Health & Wellness, Creative & Marketing, E-commerce, Real Estate, Other Services |
| `employee_count` | 0–45, segment-correlated |
| `accounting_experience` | `novice`, `intermediate`, `advanced`, `uses_bookkeeper` |
| `myob_tenure_months` | 1–96; ~20 users signed up *during* the 90-day window (fresh onboarding cohort) |
| `subscription_tier` | `Solo`, `Lite`, `Pro`, `Premier` |
| `ai_familiarity` | `low`, `medium`, `high` — general comfort with AI tools, independent of MYOB tenure |
| `baseline_engagement` | `low`, `medium`, `high` — how actively the user used core MYOB *before* Ask Iris existed for them |
| `primary_jtbd` | dominant job-to-be-done: invoicing, payroll, bas_compliance, cash_flow_visibility, reconciliation, reporting, growth_insight |
| `behaviour_archetype` | see below — drives every downstream event |
| `ask_iris_adoption_propensity` | 0–1 float, latent variable used to generate adoption, not a label users would self-report |

## Behavioural archetypes

Users are **not** drawn uniformly — each is assigned one archetype, and the archetype (plus
segment/persona attributes) parameterises everything from session cadence to Ask Iris success
rate. Target mix across the 100 users:

| Archetype | Share | Pattern |
|---|---|---|
| `core_user_ai_skeptic` | 15% | Heavy, consistent MYOB usage; actively avoids or ignores Ask Iris (low `ai_familiarity`, often `uses_bookkeeper`) |
| `discover_and_convert` | 18% | Finds Ask Iris mid-window, gets a good early answer, becomes a regular user |
| `one_and_done` | 15% | Tries Ask Iris once, gets a poor/low-confidence answer or an error, never returns |
| `shallow_repeat` | 20% | Returns repeatedly but only for simple informational questions; rarely completes a recommended action; activation never trips |
| `deep_workflow_user` | 14% | Complex queries, tolerates clarification turns, completes recommended actions, becomes habitual — MYOB's "ideal" Ask Iris customer |
| `dormant_low_engagement` | 10% | Low baseline MYOB engagement *and* low Ask Iris engagement; flight risk for both products |
| `late_bloomer` | 8% | Doesn't discover Ask Iris until the final third of the window; too little observation time for full retention curves (right-censored) |

This mix is deliberately engineered so that the dataset contains every journey the project brief
asks for (poor-answer abandonment, simple-question loyalty, clarification-to-completion, frequent
non-activated use, and workflow-driven habituation) rather than one average user repeated 100
times.

## Realistic usage shape

- **Weekly pattern:** usage is weighted toward Tuesday–Thursday business hours (9am–6pm
  Australia/Sydney), with a smaller evening/weekend tail (sole traders and micro businesses show
  more evening/weekend usage than growing businesses with office-hours staff).
- **Monthly/seasonal pattern:** a BAS-quarter effect — elevated `tax_compliance_gst_bas` queries
  and `tax_report_viewed` / reporting events in the final two weeks of each monthly/quarterly
  reporting window inside the 90 days.
- **Session structure:** sessions cluster in bursts (a user doing their books) rather than evenly
  spaced; inter-session gaps follow a long-tailed distribution per archetype (e.g.
  `dormant_low_engagement` has long, irregular gaps; `deep_workflow_user` has short, regular
  ones).
- **Churn/reactivation:** a subset of users go fully inactive for 20+ days and a smaller subset
  reactivate afterward, so retention curves aren't monotonic for every user.
