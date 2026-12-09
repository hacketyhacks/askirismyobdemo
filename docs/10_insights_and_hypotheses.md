# Product insights and hypotheses

These are findings **present in this specific generated dataset** (seed 42) — verify the exact
numbers against your own `data/*.csv` if you regenerate with a different seed. Each is phrased
as a case-interview-ready insight with the number it's grounded on, plus the generalisable
hypothesis a real MYOB dataset should be checked against. Several deliberately illustrate brief
§11's "prioritisation" and "economics" question types.

1. **Cost-per-interaction badly understates the true cost of complex queries.**
   `business_advisory` averages $0.0146/interaction but **$0.0519 per successful outcome** (3.5x)
   because only ~27% of advisory queries complete a task; `product_navigation` barely moves
   ($0.0021 → $0.0031) because it rarely needs a completed action to be "successful." *Lesson:*
   any Ask Iris cost dashboard that reports cost-per-interaction alone will systematically make
   complex-but-valuable query types look cheaper than they are to actually serve well.

2. **Entry point measurably changes outcome quality.** Conversations started from a
   `dashboard_suggestion` (contextual prompt) reach `activated_task_success` 27.6% of the time,
   vs. 22.5–22.7% from the generic top-nav or help-search entry points. *Hypothesis:* contextual
   entry points that already know what screen the user is on produce better-grounded answers —
   worth testing whether MYOB should invest in more contextual Ask Iris surfacing rather than
   only the persistent top-nav control.

3. **Activation, not mere adoption, is what correlates with product-wide engagement lift.**
   Users who hit this dataset's strict activation bar show a **+112% post-first-query product
   event rate** vs. pre; users who discovered Ask Iris but never activated show only **+29%**.
   *Hypothesis, stated carefully:* this is correlational, not causal (see caveat in
   [§9 data dictionary notes](07_data_dictionary.md)) — it's equally consistent with "Ask Iris
   drives engagement" and "already-engaging-more users are the ones who activate." A real
   experiment (e.g. staged rollout of a higher-activation entry point) would be needed to
   separate the two.

4. **The "one bad answer and gone" journey is real and archetype-concentrated.** The
   `one_and_done` archetype shows 0% D30 and D90 Ask-Iris return in this data, vs. 94%+ for
   `deep_workflow_user` and `discover_and_convert`. *Hypothesis:* first-conversation response
   quality is probably the single highest-leverage retention lever MYOB has for Ask Iris —
   more valuable to fix than any amount of post-hoc re-engagement messaging.

5. **"Returns often" and "creates value" are different populations.** `shallow_repeat` users
   return at a ~95% D90 rate (as high as the power-user archetype) but activate only ~40% of the
   time, vs. `deep_workflow_user`'s ~94% activation. *Lesson for the PM interview:* a naive
   "Ask Iris retention" metric would rate these two archetypes similarly; only the stricter
   activation definition tells you which users are actually getting business value.

6. **Clarification isn't free, and tolerance for it is archetype-dependent.** Complex categories
   (`payroll`, `business_advisory`, `workflow_assistance`) carry the highest clarification rates
   (30–50%) and the lowest success rates (48–62%) in the taxonomy design — and the generator's
   archetype-level "continue after being asked to clarify" rate ranges from 30% (`one_and_done`)
   to 85% (`deep_workflow_user`). *Hypothesis:* clarification UX (how the question is asked, how
   much friction it adds) likely matters more for the already-skeptical half of the user base
   than for power users, who'll tolerate it either way.

7. **Read-only is a structural ceiling, not just a UX choice.** Because Ask Iris cannot act on
   the user's file today (see [research summary §2](01_research_summary.md)), every "activation"
   in this dataset is necessarily a *user* completing a recommended step themselves, confirmed by
   a separate product event. *Hypothesis for the roadmap:* the MYOB press release's own framing
   ("extending beyond insight… to more sophisticated actions") suggests the single biggest lever
   for activation rate is removing that user hand-off — i.e. agentic write-capability, not better
   answers to read-only questions.

8. **Simple-question volume subsidises the complex-question cost base.** `product_navigation` +
   `accounting_education` + `invoicing` together make up ~43% of query volume at <$0.003/query,
   while `business_advisory` + `payroll` are <10% of volume but 4–7x the per-query cost.
   *Hypothesis:* a cheaper/smaller model tier for the high-volume simple categories (already
   modelled here as `iris-core-lite`) is likely the highest-ROI infra optimisation, before
   touching the already-necessary premium tier for advisory queries.

9. **Accountant-managed accounts are an underexplored segment.** `accountant_managed` and
   bookkeeper-attached accounts exist in the data as a distinct behavioural population (often
   `deep_workflow_user` or `shallow_repeat`), but the public Ask Iris material gives no sign MYOB
   has a distinct experience for the bookkeeper-as-user case. *Hypothesis worth testing on real
   data:* bookkeepers likely ask more complex, multi-account questions than the business owners
   they work for — if true, that's a segment-specific feature opportunity, not just a persona
   footnote.

10. **New-signup users and tenured users likely need different first Ask Iris experiences.**
    The dataset deliberately includes ~20 users who sign up mid-window; comparing their
    time-to-first-Ask-Iris-query and first-query category mix against tenured users (via
    `users.is_new_signup` joined to `ask_iris_events`) is a ready-made onboarding-vs-mature-user
    cut that a real MYOB dataset should be checked against.

11. **Human review is concentrated where it matters, which may itself be a blind spot.** The
    evaluation framework (by design) oversamples human review toward negative-feedback and
    low-confidence interactions (~35% human-reviewed) vs. routine successes (~8%). *Hypothesis:*
    this is the right QA strategy for catching harm, but it means MYOB likely has very little
    human-verified signal on *why* the "quietly mediocre" middle of the quality distribution
    isn't better — worth deliberately sampling a small random slice of high-confidence answers
    too, not just the flagged ones.

12. **Policy-compliance risk concentrates in exactly the categories with the worst unit
    economics.** `business_advisory` and `payroll` carry both the highest cost-per-outcome *and*
    the highest modelled policy-compliance failure rate (~8% vs. ~1.5% elsewhere) — the
    categories closest to "give me advice" are the ones where both safety and cost pressure are
    highest simultaneously, which argues for tighter guardrails (not just better prompting) on
    exactly the queries MYOB would otherwise be tempted to let the model run more freely on.

13. **Right-censoring materially changes what "D90 retention" means for recent cohorts.** The
    `late_bloomer` archetype (discovers Ask Iris in the window's final third) has D60/D90 windows
    that are mostly `_censored=True` — a dashboard that reports D90 retention without checking
    the censoring flag would quietly undercount or misdate this cohort's real retention.

14. **"Did they come back" and "did core-product usage change" tell different stories for the
    same user.** Because `user_cohorts.csv` carries both Ask-Iris-specific retention and
    `pre_iris_product_event_rate`/`post_iris_product_event_rate`, it's possible to find users who
    stopped returning to Ask Iris (D30/D60 = false) but still show elevated core product usage
    post-first-query — i.e. a single useful answer with no follow-up habit can still have
    product-wide value, which a retention-only view of Ask Iris would miss entirely.
