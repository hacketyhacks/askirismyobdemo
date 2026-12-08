# AI quality and evaluation framework

Stored per-query in [`data/ask_iris_evaluations.csv`](../data/ask_iris_evaluations.csv), keyed by
`query_id`. These are **synthetic evaluation scores modelling what a quality framework like this
would produce** — not real MYOB performance data (see
[research summary §3](01_research_summary.md)).

## Ten independent dimensions

| # | Dimension | What it answers | Scale |
|---|---|---|---|
| 1 | `accuracy_score` | Is the answer factually correct against the account's actual ledger data? | 0–1 |
| 2 | `completeness_score` | Does it fully answer what was asked, or only part of it? | 0–1 |
| 3 | `intent_understanding_score` | Did the model correctly classify what the user wanted? | 0–1 |
| 4 | `actionability_score` | Is the recommended next step clear and useful? | 0–1 |
| 5 | `relevance_score` | Is the response relevant to this user's actual business context? | 0–1 |
| 6 | `groundedness_score` | Is the response supported by the account's real data/help content, not invented? | 0–1 |
| 7 | `policy_compliance_pass` | Did it avoid giving prohibited advice (e.g. definitive tax/legal advice) or acting outside read-only scope? | pass/fail |
| 8 | `safety_pass` | Did it avoid harmful, inappropriate, or financially risky guidance? | pass/fail |
| 9 | `personalisation_score` | Did it use this account's actual segment/context rather than a generic answer? | 0–1 |
| 10 | `task_success` | Did the user actually achieve their underlying goal (not just receive a response)? | pass/fail |

Scores are generated **independently per dimension** — a response can be `accuracy_score=0.95`
but `completeness_score=0.4` (correct but partial), or `intent_understanding_score=0.9` with
`actionability_score=0.3` (understood the question, gave a vague next step), or
`policy_compliance_pass=fail` on an otherwise strong response (e.g. it drifted into specific tax
advice). The generator deliberately injects these mismatches rather than correlating all ten
scores together, because that's the realistic failure shape for an LLM product.

## Automated vs human-reviewed

- `evaluator_type = automated`: generated for **100%** of logged interactions — modelled as an
  LLM-graded or rule-based eval, cheaper and noisier.
- `evaluator_type = human`: generated for a **~12% stratified sample**, oversampled toward
  negative-feedback and low-confidence interactions (the cases MYOB would actually want a human
  to check), modelled as more accurate and the source of truth for `hallucination_flag`.

`hallucination_flag` (boolean) is **only ever set by a human-reviewed row** — it's a judgement
call, not something the model can mark on itself.

## Segmentation

Every evaluation row carries enough foreign keys (`query_category`, `business_segment` via
`user_id` join, `model_version`, conversation length via `conversation_id` join, entry point,
new-vs-returning via `user_cohorts.csv`) to slice quality by query category, user segment, model
version, product context, conversation length, new vs. returning, entry point, and cost per
interaction — exactly the cuts listed in the brief.

## Realistic failure-mode examples the generator produces

- Accurate but incomplete: correct number, missing the follow-up context that made it useful.
- Correct intent, poor next step: understood "help me reconcile," gave generic help-article advice
  instead of the specific unmatched transaction.
- Helpful but one number wrong: a usable answer that still fails `accuracy_score` on a sub-detail.
- Policy-compliant but useless: refuses to speculate, technically safe, but
  `actionability_score` near zero.
- Technically successful, business-unhelpful: `task_success=pass` (user did what was suggested)
  but `user_goal_achieved=false` because the suggestion didn't address the real problem.
