# Research summary: MYOB and Ask Iris

This document separates **verified facts** (from MYOB's own public pages, help docs, and press
coverage, accessed December 2026) from **assumptions** made to fill gaps the public record
doesn't cover. The synthetic simulation in this repo is built on top of this research — where we
assumed something, the assumption is named so it can be swapped for real data later.

Sources are linked inline. No MYOB application screens were accessed directly (would require a
live login); everything below comes from public marketing, help-centre, and press material.

## 1. MYOB core product

**Verified.** MYOB's SME product is now sold as **MYOB Business**, a tiered subscription that
folded the old "Essentials" and "AccountRight" lines into one range:

| Tier | What it covers |
|---|---|
| Solo | Entry-level, sole trader focus |
| Lite | Invoicing, bank feeds (capped at 2 accounts), expenses, GST/BAS tracking, reporting, optional payroll |
| Pro | Everything in Lite plus advanced reporting, inventory, unlimited bank feeds, payroll for growing teams |
| Premier (AccountRight Plus-equivalent) | Multi-currency and more complex financial operations |

A separate product, **MYOB Acumatica**, is a full ERP aimed at larger/more complex businesses and
has its own, separate AI Assistant — it is a different product from Ask Iris and is **not** the
subject of this simulation (noted so the two aren't conflated; see §2).

([MYOB Business pricing — Capterra](https://www.capterra.com/p/183867/MYOB-Business/pricing/),
[MYOB review 2026 — Aspire](https://aspireapp.com/en-au/blog/myob-revoew-australia))

**Assumption.** Exact current AUD pricing wasn't pinned down precisely (sources disagree and skew
to 2026 listings); this doesn't affect the simulation, which doesn't model billing amounts, only
subscription tier as a segmentation attribute.

### Target segments and personas (verified, from product positioning + help content)
- Sole traders
- Micro businesses (no employees or 1–2)
- Small businesses with employees (payroll-active)
- Growing businesses adding headcount/inventory complexity
- Businesses that work through an external accountant or bookkeeper (MYOB explicitly supports
  inviting an accountant into the file)

### Core workflows (verified from help content and product structure)
Invoicing and quotes, bill/expense entry, bank feeds and reconciliation, payroll runs, GST/BAS
preparation and lodgement, financial reporting (P&L, cash flow, aged receivables), and the
dashboard/navigation layer tying it together.

## 2. Ask Iris

**Verified — what it is.** Ask Iris is MYOB's in-product AI chat, previously called "AI
Assistant," and currently labelled **Beta**. It runs on a broader AI layer MYOB calls **"Iris by
MYOB,"** launched as what MYOB describes as an "agentic AI foundation," with three parts:

1. **Guidance and action embedded in workflows** — e.g. AI-assisted BAS data preparation, smart
   reconciliation/category suggestions.
2. **Proactive insights** — "AI Business Insights" that surface risks/opportunities unprompted.
3. **Conversational interactions** — the "Ask Iris" chat itself.

([MYOB press release, 19 Oct 2026](https://www.myob.com/au/press-releases/myob-launches-iris-by-myob-the-agentic-ai-foundation-for-future-ready-businesses),
[Ask Iris help page](https://www.myob.com/au/support/myob-business/get-help-support/ai-assistant?productview=Browser))

**Verified — what Ask Iris itself (the chat) actually does today:**
- Answers **read-only** questions about the user's own business data: income, expenses, cash
  flow, profit, outstanding invoices.
- Answers **how-to / support** questions about using the product (e.g. "How do I set up online
  payments?", "How do I invite my accountant to work on my books?").
- Answers **accounting-education** questions (e.g. "What's the difference between cash and
  accrual accounting?", "What does gross profit mean?", "What is BAS and when do I need to lodge
  it?").
- Supports **follow-up questions** in the same conversation and keeps **chat history**.
- Entry point is a persistent **"Ask Iris"** control at the top of the screen, with a "New chat"
  icon and a "Chat history" icon.

**Verified — explicit limits:**
- **"Ask Iris only reads your data. It can't make changes to your file, settings or business
  data."** It cannot take actions on the user's behalf today — this is the single most important
  constraint for the simulation's design (see §2.1 below).
- MYOB states it **"can make mistakes"** and tells users to verify figures before financial
  decisions, and to speak to a financial/tax advisor for advice.
- Available (per the help page) on **MYOB Business Lite, Pro, and AccountRight browser**; a
  community post suggests broader plan availability, so plan-level availability should be treated
  as approximate, not exact.

**Verified — stated privacy posture:** MYOB says Ask Iris data is processed and kept within
Australian systems, isn't shared with third parties, and **isn't used to train AI models**.

**Verified — roadmap direction:** The Oct 2026 press release frames Iris as evolving "beyond
insight and guidance to support more sophisticated actions and outcomes," while stating "business
owners remain in control." Read this as: **agentic/action-taking is roadmap, not current state.**

**Related but distinct:** MYOB has also announced letting SMEs reach MYOB financial data from
*external* assistants (Claude, ChatGPT) via MYOB's own data — a separate integration from Ask
Iris itself, not modelled here.

**Could not verify:** User-reported accuracy, satisfaction, or failure anecdotes — the one
community thread examined ("What can Ask Iris do?") did not render its comments through automated
fetch. No independent usage, retention, or cost data exists publicly (as expected — that's the
whole reason to simulate it).

### 2.1 Why this matters for the simulation's design
Because Ask Iris is read-only today, the simulation does **not** model Ask Iris executing
workflows directly. Instead, it models the realistic pattern implied by MYOB's own product
structure: **Ask Iris recommends a next step, and the user carries it out themselves in the core
product.** This is the same shape already used in this repo's stand-in server
([`src/iris.js`](../src/iris.js)), which returns a `nextStep` like `open_profit_and_loss` or
`send_invoice_reminders` alongside its answer — the simulation's `recommended_action` /
`action_taken` / `task_completion_status` fields extend that exact pattern, and that pattern is
also how §9 (Ask Iris's impact on broader MYOB engagement) is made measurable without inventing
agentic execution MYOB doesn't currently have.

## 2.2 Hands-on verification (live product, logged into a real MYOB Business file, 9 Dec 2026)

Everything above came from public pages. This section is different: it's from actually using Ask
Iris in a live MYOB Business file (read-only questions only — no data was changed), to ground the
simulated conversation text in real response style rather than guesswork. Eight representative
questions were asked, spanning the categories this simulation models.

**Verified — response structure and tone:**
- Answers are short (2–4 sentences), lead with the number, bold the key figures/terms, and name
  the accounting method used (e.g. "Accounting method: Accrual") under data-lookup answers.
- Data-lookup answers (profit, invoices owed) often include an **"Open [X] Report >"** deep link
  and a collapsed **"How this was calculated"** expander — both present on every data-lookup
  answer observed.
- How-to and troubleshooting answers include a **"Sources:"** list with real, specific MYOB help
  article titles as links (e.g. "Inviting your accountant or bookkeeper," "Missing bank feed
  transactions"). **This revises assumption §3.3 below** — Ask Iris *does* show source citations,
  just to help articles, not to the user's own ledger data.
- Every answer has thumbs up/down feedback icons, and 2–3 contextual follow-up suggestion chips
  tailored to what was just asked (e.g. after a profit question: "What were my expenses this
  year?", "How does this compare with last year?").
- Loading states use short, personality-driven copy that varies by question type: "Running the
  numbers…", "Checking the ledger…", "Checking with the CFO…", "Totalling things up…", "Thinking…".
- For an ambiguous time period, Ask Iris did **not** block with a clarifying question first —
  it answered with a stated best-effort assumption and invited a correction inline (e.g. "I used
  the calendar month to date because I cannot see your pay period dates. If your pay period starts
  on a different date, tell me the dates and I will check that range.") rather than refusing to
  answer until clarified.

**Verified — refusal pattern for out-of-scope / action requests**, confirming §2's "recommends,
doesn't act" framing with the *exact* real wording:
- Action request ("Can you pay this overdue bill for me?"): *"I cannot pay bills in your file. I
  can walk you through the steps to record a bill payment in MYOB Business."* — refuse the action,
  immediately offer the how-to alternative, same turn.
- Fully out-of-scope ("What GST do I owe for this quarter?"): *"I cannot help with that. I can
  answer questions about your business data or MYOB Business how-to."*

**Unexpected finding — GST/BAS questions were refused outright**, not answered. "What GST do I owe
for this quarter?" got the generic out-of-scope refusal above, not a BAS figure. This project's
`tax_compliance_gst_bas` query category had assumed a working, mostly-successful BAS/GST lookup
flow (§5 of the query taxonomy) based on the help-centre's description of "AI-assisted BAS data
preparation." The live beta behaviour suggests that capability is either not yet live, scoped
differently than the help copy implies, or gated behind a setting/plan this test file didn't have.
**This simulation keeps that category's existing success-rate numbers** (changing them would
cascade through the evaluation/cost/retention model and QA checks tuned around them), but the
*conversation text* for `tax_compliance_gst_bas` now reflects this split honestly: pure
ledger-lookup phrasing ("how much GST have I collected") is answered, while
lodgment/readiness-framed phrasing ("is my BAS ready," "what GST do I owe") uses the real refusal
wording. Flagged here so the discrepancy between the category's numeric success rate and its
real-world refusal behaviour isn't silently buried in generator code.

## 3. Documented assumptions used to fill gaps

These are invented for analytical richness and are **not MYOB facts.** Each is called out again
where it's used in the taxonomy/eval/cost docs.

1. **Model/cost architecture** — model names, token pricing, latency, and infra cost figures are
   illustrative, loosely anchored to plausible 2025–2026 LLM API pricing, not MYOB's actual stack.
2. **Specific adoption/activation/retention rates** — MYOB has not published these; the
   simulation's rates are designed to be *internally coherent and directionally realistic*
   (e.g. task-completing users retain better than users who got a poor first answer), not a
   forecast of MYOB's real numbers.
3. **"Source citations" reframed as "data sources referenced"** — **partially revised by §2.2's
   hands-on test**: Ask Iris *does* show a "Sources:" list of help-article links on how-to/
   troubleshooting answers. It does not cite sources on data-lookup answers (profit, invoices) —
   those show a report deep-link and a "How this was calculated" expander instead, not a citation
   list, because they're computed from the user's own ledger rather than retrieved from a
   document. The taxonomy's `data_sources_referenced` field models the latter (which internal data
   objects a lookup answer drew on); it does not yet model the former (which help article a how-to
   answer cited) as a separate field — a reasonable follow-up if this were extended further.
4. **Hallucination flagging** is modelled as a *human/automated evaluation outcome* on a sampled
   percentage of logged interactions, not as something an everyday user can detect and flag
   themselves (MYOB gives no evidence of a user-facing "flag as wrong" affordance beyond generic
   thumbs up/down feedback).
5. **Query category taxonomy** (§6 of the project brief) is our own synthesis, built from the
   example questions MYOB publishes plus standard SMB-accounting-assistant use cases; it is a
   reasonable taxonomy, not one MYOB has published.
