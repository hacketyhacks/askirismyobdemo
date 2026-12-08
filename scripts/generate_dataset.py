"""Generate the synthetic Ask Iris / MYOB product analytics dataset.

Produces the 9 CSVs documented in docs/ under data/. Fully deterministic
(seeded) so re-running reproduces the same dataset byte-for-byte.
"""
import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

RNG_SEED = 42
rng = random.Random(RNG_SEED)

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

N_ACCOUNTS = 90
N_BOOKKEEPER_USERS = 10  # extra users attached to existing accounts -> 100 users total
N_NEW_SIGNUP_OWNERS = 20

START_DATE = date(2026, 9, 9)
END_DATE = date(2026, 12, 7)
WINDOW_DAYS = (END_DATE - START_DATE).days + 1  # 90
WINDOW_END_DT = datetime.combine(END_DATE, datetime.max.time().replace(microsecond=0))


def clamp_to_window(ts):
    return min(ts, WINDOW_END_DT)

TZ = "Australia/Sydney"

INDUSTRIES = [
    "Retail", "Hospitality", "Construction & Trades", "Professional Services",
    "Health & Wellness", "Creative & Marketing", "E-commerce", "Real Estate",
    "Other Services",
]

SEGMENT_WEIGHTS = [
    ("sole_trader", 0.28),
    ("micro_business", 0.27),
    ("small_business", 0.22),
    ("growing_business", 0.13),
    ("accountant_managed", 0.10),
]

TIER_BY_SEGMENT = {
    "sole_trader": [("Solo", 0.55), ("Lite", 0.40), ("Pro", 0.05)],
    "micro_business": [("Solo", 0.15), ("Lite", 0.55), ("Pro", 0.30)],
    "small_business": [("Lite", 0.25), ("Pro", 0.60), ("Premier", 0.15)],
    "growing_business": [("Pro", 0.45), ("Premier", 0.55)],
    "accountant_managed": [("Lite", 0.20), ("Pro", 0.50), ("Premier", 0.30)],
}

EMPLOYEE_RANGE_BY_SEGMENT = {
    "sole_trader": (0, 0),
    "micro_business": (0, 3),
    "small_business": (2, 12),
    "growing_business": (8, 45),
    "accountant_managed": (0, 15),
}

ARCHETYPE_WEIGHTS = [
    ("core_user_ai_skeptic", 15),
    ("discover_and_convert", 18),
    ("one_and_done", 15),
    ("shallow_repeat", 20),
    ("deep_workflow_user", 14),
    ("dormant_low_engagement", 10),
    ("late_bloomer", 8),
]

ARCHETYPE_PROFILE = {
    "core_user_ai_skeptic": dict(ai_familiarity=("low", 0.8, "medium", 0.2), baseline=("high", 0.7, "medium", 0.3),
                                  weekly_sessions=(2.8, 5.0), discover_p=0.12, discover_window=(0, 90)),
    "discover_and_convert": dict(ai_familiarity=("medium", 0.6, "high", 0.4), baseline=("medium", 0.5, "high", 0.5),
                                  weekly_sessions=(1.7, 3.8), discover_p=0.97, discover_window=(0, 35)),
    "one_and_done": dict(ai_familiarity=("low", 0.4, "medium", 0.6), baseline=("low", 0.3, "medium", 0.5, "high", 0.2),
                          weekly_sessions=(0.6, 2.2), discover_p=0.95, discover_window=(0, 50)),
    "shallow_repeat": dict(ai_familiarity=("medium", 0.7, "high", 0.3), baseline=("low", 0.2, "medium", 0.6, "high", 0.2),
                            weekly_sessions=(1.1, 2.8), discover_p=0.97, discover_window=(0, 40)),
    "deep_workflow_user": dict(ai_familiarity=("medium", 0.4, "high", 0.6), baseline=("medium", 0.4, "high", 0.6),
                                weekly_sessions=(2.2, 4.9), discover_p=0.98, discover_window=(0, 30)),
    "dormant_low_engagement": dict(ai_familiarity=("low", 0.7, "medium", 0.3), baseline=("low", 0.9, "medium", 0.1),
                                    weekly_sessions=(0, 1.1), discover_p=0.25, discover_window=(10, 85)),
    "late_bloomer": dict(ai_familiarity=("medium", 0.6, "high", 0.4), baseline=("medium", 0.6, "high", 0.4),
                          weekly_sessions=(1.7, 3.8), discover_p=0.95, discover_window=(60, 85)),
}

JTBD_LIST = ["invoicing", "payroll", "bas_compliance", "cash_flow_visibility", "reconciliation", "reporting", "growth_insight"]
DEVICES = [("desktop", 0.72), ("mobile", 0.22), ("tablet", 0.06)]
SOURCE_CHANNELS = [("web_app", 0.78), ("mobile_app", 0.19), ("api", 0.03)]

_id_counters = {}


def next_id(prefix):
    _id_counters[prefix] = _id_counters.get(prefix, 0) + 1
    return f"{prefix}_{_id_counters[prefix]:06d}"


def weighted_choice(options_with_weights):
    options, weights = zip(*options_with_weights)
    return rng.choices(options, weights=weights, k=1)[0]


def weighted_pairs_choice(flat_profile):
    # flat_profile like ("low", 0.8, "medium", 0.2) -> weighted choice
    pairs = [(flat_profile[i], flat_profile[i + 1]) for i in range(0, len(flat_profile), 2)]
    return weighted_choice(pairs)


def random_date_in_window(start_offset=0, end_offset=WINDOW_DAYS - 1):
    offset = rng.randint(start_offset, end_offset)
    return START_DATE + timedelta(days=offset)


WEEKDAY_MULT = [0.95, 1.15, 1.25, 1.2, 1.0, 0.35, 0.3]  # Mon..Sun


def day_multiplier(d: date, weekend_worker: bool):
    mult = WEEKDAY_MULT[d.weekday()]
    if weekend_worker and d.weekday() >= 5:
        mult = 0.75
    if d.day >= 26:  # month-end / BAS-ish reporting bump
        mult *= 1.4
    return mult


def business_hour_datetime(d: date):
    # weighted toward 9am-6pm, light evening tail, rare early morning
    bucket = rng.choices(
        ["early", "core", "evening"], weights=[0.06, 0.78, 0.16], k=1
    )[0]
    if bucket == "early":
        hour = rng.randint(6, 8)
    elif bucket == "core":
        hour = rng.randint(9, 17)
    else:
        hour = rng.randint(18, 22)
    minute = rng.randint(0, 59)
    second = rng.randint(0, 59)
    return datetime(d.year, d.month, d.day, hour, minute, second)


# ---------------------------------------------------------------------------
# Users & accounts
# ---------------------------------------------------------------------------

def generate_users_and_accounts():
    accounts = []
    users = []

    for i in range(1, N_ACCOUNTS + 1):
        account_id = f"acct_{i:04d}"
        segment = weighted_choice(SEGMENT_WEIGHTS)
        industry = rng.choice(INDUSTRIES)
        tier = weighted_choice(TIER_BY_SEGMENT[segment])
        lo, hi = EMPLOYEE_RANGE_BY_SEGMENT[segment]
        employee_count = rng.randint(lo, hi) if hi > lo else lo
        uses_external_accountant = segment == "accountant_managed" or rng.random() < 0.12
        accounts.append(dict(
            account_id=account_id,
            business_name=f"Business {i:03d} {industry.split(' ')[0]}",
            industry=industry,
            customer_segment=segment,
            subscription_tier=tier,
            employee_count=employee_count,
            uses_external_accountant=uses_external_accountant,
            primary_region="AU",
        ))

    new_signup_account_idx = set(rng.sample(range(N_ACCOUNTS), N_NEW_SIGNUP_OWNERS))

    archetype_pool = []
    for name, weight in ARCHETYPE_WEIGHTS:
        archetype_pool.extend([name] * weight)
    rng.shuffle(archetype_pool)
    archetype_iter = iter(archetype_pool)

    owner_user_by_account = {}
    for idx, acct in enumerate(accounts):
        archetype = next(archetype_iter)
        profile = ARCHETYPE_PROFILE[archetype]
        is_new_signup = idx in new_signup_account_idx
        if is_new_signup:
            signup_date = random_date_in_window(0, 55)
            tenure_months = 0
        else:
            tenure_months = rng.randint(2, 96)
            signup_date = START_DATE - timedelta(days=tenure_months * 30 + rng.randint(0, 29))

        user_id = f"user_{idx + 1:04d}"
        user = dict(
            user_id=user_id,
            account_id=acct["account_id"],
            user_role="owner",
            customer_segment=acct["customer_segment"],
            industry=acct["industry"],
            employee_count=acct["employee_count"],
            accounting_experience=weighted_choice([
                ("novice", 0.3), ("intermediate", 0.35), ("advanced", 0.15), ("uses_bookkeeper", 0.2),
            ]),
            myob_tenure_months=tenure_months,
            subscription_tier=acct["subscription_tier"],
            ai_familiarity=weighted_pairs_choice(profile["ai_familiarity"]),
            baseline_engagement=weighted_pairs_choice(profile["baseline"]),
            primary_jtbd=rng.choice(JTBD_LIST if acct["employee_count"] > 0 else [j for j in JTBD_LIST if j != "payroll"]),
            behaviour_archetype=archetype,
            ask_iris_adoption_propensity=round(min(0.99, max(0.01, rng.gauss(profile["discover_p"], 0.07))), 3),
            is_new_signup=is_new_signup,
            signup_date=signup_date.isoformat(),
            device_primary=weighted_choice(DEVICES),
            region="AU",
            timezone=TZ,
            weekend_worker=acct["customer_segment"] in ("sole_trader", "micro_business") and rng.random() < 0.4,
            weekly_session_target=rng.uniform(*profile["weekly_sessions"]),
            discover_window=profile["discover_window"],
        )
        users.append(user)
        owner_user_by_account[acct["account_id"]] = user

    bookkeeper_candidate_accounts = [a for a in accounts if a["uses_external_accountant"]]
    rng.shuffle(bookkeeper_candidate_accounts)
    for i, acct in enumerate(bookkeeper_candidate_accounts[:N_BOOKKEEPER_USERS]):
        owner = owner_user_by_account[acct["account_id"]]
        archetype = rng.choice(["deep_workflow_user", "shallow_repeat", "core_user_ai_skeptic"])
        profile = ARCHETYPE_PROFILE[archetype]
        user_id = f"user_{N_ACCOUNTS + i + 1:04d}"
        users.append(dict(
            user_id=user_id,
            account_id=acct["account_id"],
            user_role="bookkeeper",
            customer_segment=acct["customer_segment"],
            industry=acct["industry"],
            employee_count=acct["employee_count"],
            accounting_experience="advanced",
            myob_tenure_months=owner["myob_tenure_months"],
            subscription_tier=acct["subscription_tier"],
            ai_familiarity=weighted_pairs_choice(profile["ai_familiarity"]),
            baseline_engagement=weighted_pairs_choice(profile["baseline"]),
            primary_jtbd="reporting",
            behaviour_archetype=archetype,
            ask_iris_adoption_propensity=round(min(0.99, max(0.01, rng.gauss(profile["discover_p"], 0.07))), 3),
            is_new_signup=False,
            signup_date=owner["signup_date"],
            device_primary=weighted_choice(DEVICES),
            region="AU",
            timezone=TZ,
            weekend_worker=False,
            weekly_session_target=rng.uniform(*profile["weekly_sessions"]),
            discover_window=profile["discover_window"],
        ))

    return accounts, users


# ---------------------------------------------------------------------------
# Layer A: core MYOB product events
# ---------------------------------------------------------------------------

PRODUCT_EVENT_SPECS = {
    "account_created": dict(area="account", feature="signup", duration=(0, 5)),
    "onboarding_started": dict(area="onboarding", feature="onboarding_wizard", duration=(30, 180)),
    "onboarding_completed": dict(area="onboarding", feature="onboarding_wizard", duration=(0, 10)),
    "business_profile_completed": dict(area="onboarding", feature="business_profile", duration=(60, 240)),
    "first_invoice_created": dict(area="sales", feature="invoicing", duration=(90, 300)),
    "first_bank_account_connected": dict(area="banking", feature="bank_feeds", duration=(60, 240)),
    "login": dict(area="auth", feature="login", duration=(0, 3)),
    "session_started": dict(area="session", feature="session", duration=(0, 0)),
    "session_ended": dict(area="session", feature="session", duration=(0, 0)),
    "navigation_viewed": dict(area="navigation", feature="navigation", duration=(5, 40)),
    "dashboard_viewed": dict(area="dashboard", feature="dashboard", duration=(10, 90)),
    "search_performed": dict(area="search", feature="global_search", duration=(5, 30)),
    "invoice_created": dict(area="sales", feature="invoicing", duration=(60, 240)),
    "invoice_sent": dict(area="sales", feature="invoicing", duration=(5, 30)),
    "invoice_viewed": dict(area="sales", feature="invoicing", duration=(5, 60)),
    "invoice_reminder_sent": dict(area="sales", feature="invoicing", duration=(5, 20)),
    "payment_received": dict(area="sales", feature="payments", duration=(5, 30)),
    "quote_created": dict(area="sales", feature="quoting", duration=(60, 200)),
    "quote_converted_to_invoice": dict(area="sales", feature="quoting", duration=(10, 40)),
    "bill_created": dict(area="purchases", feature="bills", duration=(60, 200)),
    "bill_paid": dict(area="purchases", feature="bills", duration=(10, 40)),
    "bank_transaction_imported": dict(area="banking", feature="bank_feeds", duration=(5, 20)),
    "bank_transaction_matched": dict(area="banking", feature="bank_feeds", duration=(10, 60)),
    "bank_account_connected": dict(area="banking", feature="bank_feeds", duration=(60, 200)),
    "bank_reconciliation_completed": dict(area="banking", feature="reconciliation", duration=(120, 600)),
    "expense_recorded": dict(area="expenses", feature="expenses", duration=(30, 120)),
    "payroll_run_started": dict(area="payroll", feature="payroll", duration=(60, 200)),
    "payroll_run_completed": dict(area="payroll", feature="payroll", duration=(120, 480)),
    "report_generated": dict(area="reporting", feature="reports", duration=(10, 90)),
    "tax_report_viewed": dict(area="tax", feature="gst_bas", duration=(20, 120)),
    "bas_prepared": dict(area="tax", feature="gst_bas", duration=(120, 480)),
}

EVENT_DEPENDENCIES = {
    "bank_reconciliation_completed": ["bank_transaction_imported", "bank_transaction_matched"],
    "bank_transaction_matched": ["bank_transaction_imported"],
    "invoice_sent": ["invoice_created"],
    "payment_received": ["invoice_sent"],
    "payroll_run_completed": ["payroll_run_started"],
    "quote_converted_to_invoice": ["quote_created"],
    "bill_paid": ["bill_created"],
    "invoice_reminder_sent": ["invoice_sent"],
}

REPORT_WORKFLOWS = ["profit_and_loss", "aged_receivables", "cash_flow", "balance_sheet", "payroll_summary"]


def core_action_pool(user):
    pool = ["invoice_created", "invoice_viewed", "bank_transaction_imported", "bank_transaction_matched",
            "expense_recorded", "report_generated", "dashboard_viewed", "navigation_viewed"]
    if user["employee_count"] > 0:
        pool += ["payroll_run_started", "payroll_run_completed"]
    if user["customer_segment"] in ("small_business", "growing_business"):
        pool += ["quote_created", "quote_converted_to_invoice", "bill_created", "bill_paid"]
    pool += ["invoice_sent", "payment_received", "bank_reconciliation_completed", "search_performed",
             "tax_report_viewed", "bas_prepared"]
    return pool


class ProductEventSink:
    """Accumulates product events and tracks per-user 'ever emitted' state for dependency ordering."""

    def __init__(self):
        self.events = []
        self.emitted_by_user = {}

    def _mk(self, user, session_id, event_name, ts, workflow_name=None, success=True):
        ts = clamp_to_window(ts)
        spec = PRODUCT_EVENT_SPECS[event_name]
        lo, hi = spec["duration"]
        self.events.append(dict(
            event_id=next_id("pev"),
            user_id=user["user_id"],
            account_id=user["account_id"],
            session_id=session_id,
            event_name=event_name,
            event_timestamp=ts.isoformat(),
            product_area=spec["area"],
            feature_name=spec["feature"],
            workflow_name=workflow_name or spec["feature"],
            device_type=user["device_primary"],
            subscription_tier=user["subscription_tier"],
            customer_segment=user["customer_segment"],
            success_status="success" if success else "failed",
            duration_seconds=rng.randint(lo, hi) if hi > lo else lo,
            source_channel=weighted_choice(SOURCE_CHANNELS),
        ))
        self.emitted_by_user.setdefault(user["user_id"], set()).add(event_name)

    def emit(self, user, session_id, event_name, ts, workflow_name=None, success=True):
        deps = EVENT_DEPENDENCIES.get(event_name, [])
        done = self.emitted_by_user.get(user["user_id"], set())
        dep_ts = ts
        for dep in deps:
            if dep not in done:
                dep_ts -= timedelta(minutes=rng.randint(1, 4))
                self.emit(user, session_id, dep, dep_ts)
                done = self.emitted_by_user[user["user_id"]]
        self._mk(user, session_id, event_name, ts, workflow_name=workflow_name, success=success)
        return ts


def generate_onboarding_events(sink: ProductEventSink, user):
    signup_date = date.fromisoformat(user["signup_date"])
    ts = business_hour_datetime(signup_date)
    session_id = next_id("sess")
    ts = sink.emit(user, session_id, "account_created", ts)
    ts = sink.emit(user, session_id, "onboarding_started", ts + timedelta(minutes=1))
    if rng.random() < 0.87:
        ts = sink.emit(user, session_id, "business_profile_completed", ts + timedelta(minutes=rng.randint(2, 8)))
        ts = sink.emit(user, session_id, "onboarding_completed", ts + timedelta(minutes=rng.randint(1, 5)))
        if rng.random() < 0.75:
            ts = sink.emit(user, session_id, "first_bank_account_connected", ts + timedelta(minutes=rng.randint(2, 15)))
        if rng.random() < 0.8:
            sink.emit(user, session_id, "first_invoice_created", ts + timedelta(minutes=rng.randint(2, 20)))


def active_days_for_user(user):
    base_weekly = user["weekly_session_target"]
    base_daily_p = base_weekly / 7.0
    active = []
    streak = 0
    dormant_gap = None
    if user["behaviour_archetype"] == "dormant_low_engagement" and rng.random() < 0.6:
        gap_start = rng.randint(10, 50)
        dormant_gap = (gap_start, gap_start + rng.randint(15, 30))

    start_offset = 0
    if user["is_new_signup"]:
        start_offset = (date.fromisoformat(user["signup_date"]) - START_DATE).days

    for offset in range(max(0, start_offset), WINDOW_DAYS):
        d = START_DATE + timedelta(days=offset)
        if dormant_gap and dormant_gap[0] <= offset <= dormant_gap[1]:
            streak = 0
            continue
        p = base_daily_p * day_multiplier(d, user["weekend_worker"])
        p *= 1.35 if streak > 0 else 1.0
        p = min(p, 0.92)
        if rng.random() < p:
            active.append(offset)
            streak += 1
        else:
            streak = 0
    return active


def generate_session_events(sink: ProductEventSink, user, offset):
    d = START_DATE + timedelta(days=offset)
    n_sessions = 1 if rng.random() > 0.08 else 2
    pool = core_action_pool(user)
    # Pre-draw and sort same-day session start times so a later session in the
    # loop never lands chronologically before an earlier one (which would
    # break dependency ordering, e.g. invoice_created before invoice_sent).
    session_starts = sorted(business_hour_datetime(d) for _ in range(n_sessions))
    for ts in session_starts:
        session_id = next_id("sess")
        sink.emit(user, session_id, "login", ts)
        ts += timedelta(seconds=rng.randint(1, 5))
        sink.emit(user, session_id, "session_started", ts)
        ts += timedelta(seconds=rng.randint(2, 10))
        sink.emit(user, session_id, "dashboard_viewed", ts)

        n_actions = rng.randint(1, 4)
        for _ in range(n_actions):
            ts += timedelta(minutes=rng.randint(1, 12))
            event_name = rng.choice(pool)
            workflow_name = rng.choice(REPORT_WORKFLOWS) if event_name == "report_generated" else None
            success = rng.random() > 0.04
            sink.emit(user, session_id, event_name, ts, workflow_name=workflow_name, success=success)

        ts += timedelta(minutes=rng.randint(1, 8))
        sink.emit(user, session_id, "session_ended", ts)


def generate_product_events(users):
    sink = ProductEventSink()
    for user in users:
        if user["is_new_signup"]:
            generate_onboarding_events(sink, user)
        for offset in active_days_for_user(user):
            generate_session_events(sink, user, offset)
    return sink


# ---------------------------------------------------------------------------
# Layer B: Ask Iris events, evaluations, costs, conversations
# ---------------------------------------------------------------------------

CATEGORY_PARAMS = {
    "product_navigation": dict(weight=0.16, hard_action=False, model="iris-core-lite",
                                clar_p=0.05, success_p=0.93, tok_in=(40, 120), tok_out=(80, 220),
                                latency=(900, 1800), actions=[(None, 0.5), ("open_help_article", 0.5)]),
    "accounting_education": dict(weight=0.14, hard_action=False, model="iris-core-lite",
                                  clar_p=0.05, success_p=0.95, tok_in=(40, 100), tok_out=(150, 350),
                                  latency=(1000, 2000), actions=[(None, 0.7), ("open_help_article", 0.3)]),
    "troubleshooting": dict(weight=0.11, hard_action=False, model="iris-core-pro",
                             clar_p=0.25, success_p=0.72, tok_in=(60, 160), tok_out=(150, 320),
                             latency=(1500, 3000), actions=[(None, 0.4), ("open_help_article", 0.35), ("connect_bank_account", 0.25)]),
    "transaction_management": dict(weight=0.10, hard_action=True, model="iris-core-pro",
                                    clar_p=0.30, success_p=0.68, tok_in=(70, 180), tok_out=(120, 280),
                                    latency=(1500, 3200), actions=[("start_bank_reconciliation", 0.75), (None, 0.25)]),
    "invoicing": dict(weight=0.13, hard_action=True, model="iris-core-lite",
                       clar_p=0.10, success_p=0.90, tok_in=(40, 120), tok_out=(100, 250),
                       latency=(900, 1900), actions=[("review_overdue_invoices", 0.4), ("send_invoice_reminders", 0.35), (None, 0.25)]),
    "payroll": dict(weight=0.05, hard_action=True, model="iris-core-advisory",
                     clar_p=0.45, success_p=0.60, tok_in=(90, 220), tok_out=(200, 420),
                     latency=(2200, 4200), actions=[("open_payroll_report", 0.7), (None, 0.3)]),
    "reporting_insights": dict(weight=0.14, hard_action=True, model="iris-core-pro",
                                clar_p=0.12, success_p=0.85, tok_in=(50, 140), tok_out=(130, 300),
                                latency=(1300, 2600), actions=[("open_profit_and_loss", 0.65), (None, 0.35)]),
    "tax_compliance_gst_bas": dict(weight=0.08, hard_action=True, model="iris-core-pro",
                                    clar_p=0.30, success_p=0.70, tok_in=(70, 170), tok_out=(160, 340),
                                    latency=(1600, 3200), actions=[("open_bas_report", 0.7), (None, 0.3)]),
    "workflow_assistance": dict(weight=0.04, hard_action=True, model="iris-core-pro",
                                 clar_p=0.40, success_p=0.62, tok_in=(80, 190), tok_out=(180, 360),
                                 latency=(1800, 3600), actions=[("start_bank_reconciliation", 0.6), (None, 0.4)]),
    "business_advisory": dict(weight=0.02, hard_action=False, model="iris-core-advisory",
                               clar_p=0.50, success_p=0.48, tok_in=(100, 260), tok_out=(260, 520),
                               latency=(2500, 5000), actions=[("open_profit_and_loss", 0.5), (None, 0.5)]),
    "out_of_scope": dict(weight=0.03, hard_action=False, model="iris-core-lite",
                          clar_p=0.0, success_p=0.0, tok_in=(20, 80), tok_out=(30, 90),
                          latency=(500, 1200), actions=[(None, 1.0)]),
}

MODEL_RATES = {
    "iris-core-lite": dict(in_rate=0.0015, out_rate=0.0060, version="2026.06"),
    "iris-core-pro": dict(in_rate=0.0040, out_rate=0.0160, version="2026.06"),
    "iris-core-advisory": dict(in_rate=0.0080, out_rate=0.0300, version="2026.03"),
}

RECOMMENDED_ACTION_TO_PRODUCT_EVENT = {
    "open_profit_and_loss": ("report_generated", "profit_and_loss"),
    "send_invoice_reminders": ("invoice_reminder_sent", None),
    "open_payroll_report": ("report_generated", "payroll_summary"),
    "open_bas_report": ("bas_prepared", None),
    "start_bank_reconciliation": ("bank_reconciliation_completed", None),
    "review_overdue_invoices": ("invoice_viewed", "aged_receivables"),
    "connect_bank_account": ("bank_account_connected", None),
}

CATEGORY_TO_PRODUCT_CONTEXT = {
    "product_navigation": "general", "accounting_education": "general", "troubleshooting": "banking",
    "transaction_management": "banking", "invoicing": "invoices", "payroll": "payroll",
    "reporting_insights": "reports", "tax_compliance_gst_bas": "tax", "workflow_assistance": "banking",
    "business_advisory": "reports", "out_of_scope": "general",
}

ENTRY_POINTS = [("top_nav_ask_iris", 0.70), ("dashboard_suggestion", 0.20), ("help_search_redirect", 0.10)]

SHALLOW_HARD_DAMPING = 0.12
DEEP_HARD_BOOST = 1.8

SUCCESS_MULT_BY_ARCHETYPE = {
    "one_and_done": 0.55, "core_user_ai_skeptic": 0.70, "shallow_repeat": 0.92,
}


def category_weights_for_archetype(archetype):
    items = []
    for cat, p in CATEGORY_PARAMS.items():
        w = p["weight"]
        if archetype == "shallow_repeat" and p["hard_action"]:
            w *= SHALLOW_HARD_DAMPING
        if archetype == "deep_workflow_user" and p["hard_action"]:
            w *= DEEP_HARD_BOOST
        if archetype == "deep_workflow_user" and cat in ("business_advisory", "payroll", "workflow_assistance"):
            w *= 1.6
        items.append((cat, w))
    return items


def action_taken_prob(archetype, hard):
    base = {
        "deep_workflow_user": 0.72, "discover_and_convert": 0.52, "late_bloomer": 0.45,
        "shallow_repeat": 0.08, "one_and_done": 0.30, "core_user_ai_skeptic": 0.25,
        "dormant_low_engagement": 0.20,
    }.get(archetype, 0.3)
    return base if hard else min(0.95, base + 0.25)


def clarification_continue_prob(archetype):
    return {
        "deep_workflow_user": 0.85, "discover_and_convert": 0.65, "late_bloomer": 0.6,
        "shallow_repeat": 0.45, "one_and_done": 0.30, "core_user_ai_skeptic": 0.35,
        "dormant_low_engagement": 0.40,
    }.get(archetype, 0.5)


def conversation_plan(archetype):
    """Returns (n_conversations, mean_gap_days)."""
    return {
        "core_user_ai_skeptic": (1, 0),
        "discover_and_convert": (rng.randint(12, 24), 5),
        "one_and_done": (1, 0),
        "shallow_repeat": (rng.randint(14, 24), 3),
        "deep_workflow_user": (rng.randint(15, 27), 3),
        "dormant_low_engagement": (rng.choices([0, 1, 2, 3], weights=[0.4, 0.3, 0.2, 0.1])[0], 10),
        "late_bloomer": (rng.randint(6, 12), 4),
    }[archetype]


class AskIrisGenerator:
    def __init__(self, product_sink: ProductEventSink):
        self.sink = product_sink
        self.events = []
        self.evaluations = []
        self.costs = []
        self.conversations = []

    def _bounded_datetime(self, offset_days, user):
        offset_days = max(0, min(WINDOW_DAYS - 1, offset_days))
        if user["is_new_signup"]:
            signup_offset = (date.fromisoformat(user["signup_date"]) - START_DATE).days
            offset_days = max(offset_days, signup_offset)
        d = START_DATE + timedelta(days=offset_days)
        return business_hour_datetime(d)

    def generate_for_user(self, user):
        archetype = user["behaviour_archetype"]
        profile = ARCHETYPE_PROFILE[archetype]
        opens = rng.random() < user["ask_iris_adoption_propensity"]
        discover_offset = rng.randint(*profile["discover_window"])

        if not opens:
            if rng.random() < 0.5:
                ts = self._bounded_datetime(discover_offset, user)
                self._emit(user, next_id("sess"), "ask_iris_entry_point_viewed", ts, conversation_id=None, query_id=None)
            return

        n_conv, mean_gap = conversation_plan(archetype)
        if n_conv == 0:
            ts = self._bounded_datetime(discover_offset, user)
            self._emit(user, next_id("sess"), "ask_iris_entry_point_viewed", ts, conversation_id=None, query_id=None)
            return

        offset = discover_offset
        entry_ts = self._bounded_datetime(offset, user)
        session_id = next_id("sess")
        self._emit(user, session_id, "ask_iris_entry_point_viewed", entry_ts, conversation_id=None, query_id=None)
        open_ts = entry_ts + timedelta(seconds=rng.randint(5, 60))
        self._emit(user, session_id, "ask_iris_opened", open_ts, conversation_id=None, query_id=None)

        first = True
        for i in range(n_conv):
            if i == 0:
                conv_ts = open_ts + timedelta(seconds=rng.randint(5, 45))
            else:
                gap = max(1, int(rng.expovariate(1 / max(mean_gap, 1))))
                offset += gap
                if offset >= WINDOW_DAYS:
                    break
                conv_ts = self._bounded_datetime(offset, user)
            self._generate_conversation(user, conv_ts, is_first=first, archetype=archetype)
            first = False

    def _emit(self, user, session_id, event_name, ts, conversation_id, query_id, **props):
        ts = clamp_to_window(ts)
        row = dict(
            event_id=next_id("aev"), conversation_id=conversation_id, query_id=query_id,
            user_id=user["user_id"], account_id=user["account_id"], session_id=session_id,
            event_name=event_name, event_timestamp=ts.isoformat(),
            user_persona=user["behaviour_archetype"], business_segment=user["customer_segment"],
            device_type=user["device_primary"],
        )
        row.update(props)
        self.events.append(row)
        return ts

    def _generate_conversation(self, user, start_ts, is_first, archetype):
        conversation_id = next_id("conv")
        session_id = next_id("sess")
        entry_point = weighted_choice(ENTRY_POINTS)
        cat_weights = category_weights_for_archetype(archetype)
        ts = start_ts
        turn = 0
        max_turns = 4
        categories_seen = []
        had_negative, had_positive, led_to_action = False, False, False
        total_tokens, total_cost = 0, 0.0
        terminal_status = None

        if is_first:
            self._emit(user, session_id, "ask_iris_first_use", ts, conversation_id, None)

        while turn < max_turns:
            turn += 1
            category = weighted_choice(cat_weights)
            params = CATEGORY_PARAMS[category]
            categories_seen.append(category)
            query_id = next_id("q")
            ts += timedelta(seconds=rng.randint(5, 40))
            product_context = CATEGORY_TO_PRODUCT_CONTEXT[category]
            complexity = "high" if params["model"] == "iris-core-advisory" else ("medium" if params["model"] == "iris-core-pro" else "low")
            tok_in = rng.randint(*params["tok_in"])
            query_length = int(tok_in * rng.uniform(3.8, 5.2))

            self._emit(user, session_id, "ask_iris_query_submitted", ts, conversation_id, query_id,
                       query_category=category, query_intent=category, query_complexity=complexity,
                       entry_point=entry_point if turn == 1 else "follow_up", product_context=product_context,
                       feature_context=product_context, query_length=query_length, turn_number=turn)

            clar_count = 0
            clar_required = rng.random() < params["clar_p"]
            if clar_required:
                clar_count = 1
                ts += timedelta(seconds=rng.randint(10, 30))
                self._emit(user, session_id, "ask_iris_clarification_requested", ts, conversation_id, query_id,
                           query_category=category, turn_number=turn)
                if rng.random() > clarification_continue_prob(archetype):
                    ts += timedelta(seconds=rng.randint(5, 20))
                    self._emit(user, session_id, "ask_iris_session_abandoned", ts, conversation_id, query_id,
                               query_category=category, response_status="abandoned_after_clarification",
                               task_completion_status="not_applicable", turn_number=turn)
                    terminal_status = "clarification_abandoned"
                    break
                ts += timedelta(seconds=rng.randint(15, 60))
                self._emit(user, session_id, "ask_iris_clarification_provided", ts, conversation_id, query_id,
                           query_category=category, turn_number=turn)

            effective_success_p = min(0.97, (params["success_p"] + (0.08 if clar_required else 0.0) + (0.05 if entry_point == "dashboard_suggestion" else 0.0))
                                       * SUCCESS_MULT_BY_ARCHETYPE.get(archetype, 1.0))
            roll = rng.random()
            tok_out = rng.randint(*params["tok_out"])
            latency_ms = rng.randint(*params["latency"])
            model_name = params["model"]
            rates = MODEL_RATES[model_name]
            input_cost = round(tok_in / 1000 * rates["in_rate"], 6)
            output_cost = round(tok_out / 1000 * rates["out_rate"], 6)
            retrieval_cost = round(0.0008 + (0.0006 if category in ("reporting_insights", "business_advisory", "tax_compliance_gst_bas") else 0.0), 6)
            tool_cost = round(0.0005 if params["hard_action"] else 0.0, 6)
            infra_cost = 0.0003
            total_interaction_cost = round(input_cost + output_cost + retrieval_cost + tool_cost + infra_cost, 6)

            response_confidence = None
            error_type = None
            recommended_action = None
            action_taken = False
            task_completion_status = "not_applicable"

            if category == "out_of_scope":
                response_status = "refused"
                response_confidence = round(rng.uniform(0.80, 0.95), 3)
            elif roll < 0.02:
                response_status, error_type = "timeout", "timeout"
            elif roll < 0.035:
                response_status = "error"
                error_type = rng.choice(["model_error", "data_sync_error", "rate_limited"])
            elif rng.random() < effective_success_p:
                response_status = "answered"
                response_confidence = round(rng.uniform(0.72, 0.98), 3)
            else:
                response_status = rng.choices(["low_confidence", "unanswered"], weights=[0.8, 0.2])[0]
                response_confidence = round(rng.uniform(0.15, 0.55), 3) if response_status == "low_confidence" else None

            ts += timedelta(milliseconds=latency_ms)
            response_length = int(tok_out * rng.uniform(3.8, 5.2)) if response_status == "answered" else 0

            if response_status == "answered":
                recommended_action = weighted_choice(params["actions"])
                if recommended_action:
                    data_sources = rng.sample(
                        ["profit_and_loss_report", "invoice_list", "bank_feed", "payroll_summary", "bas_worksheet", "help_centre"], k=rng.randint(1, 2)
                    )
                else:
                    data_sources = rng.sample(["help_centre", "profit_and_loss_report", "invoice_list"], k=1)

                self._emit(user, session_id, "ask_iris_response_generated", ts, conversation_id, query_id,
                           query_category=category, model_name=model_name, model_version=rates["version"],
                           model_latency_ms=latency_ms, time_to_first_token_ms=int(latency_ms * rng.uniform(0.2, 0.4)),
                           input_tokens=tok_in, output_tokens=tok_out, total_tokens=tok_in + tok_out,
                           estimated_inference_cost_usd=round(input_cost + output_cost, 6),
                           response_confidence=response_confidence, response_status=response_status,
                           response_length=response_length, data_sources_referenced=";".join(data_sources),
                           clarification_required=clar_required, clarification_count=clar_count,
                           recommended_action=recommended_action, turn_number=turn)
                ts += timedelta(seconds=rng.randint(2, 15))
                self._emit(user, session_id, "ask_iris_response_viewed", ts, conversation_id, query_id, turn_number=turn)

                hard = params["hard_action"] and recommended_action is not None
                if recommended_action:
                    self._emit(user, session_id, "ask_iris_action_recommended", ts, conversation_id, query_id,
                               recommended_action=recommended_action, turn_number=turn)
                    if rng.random() < action_taken_prob(archetype, hard):
                        action_taken = True
                        action_ts = ts + timedelta(minutes=rng.randint(1, 45))
                        self._emit(user, session_id, "ask_iris_action_started", action_ts, conversation_id, query_id,
                                   recommended_action=recommended_action, turn_number=turn)
                        completed = rng.random() < (0.82 if hard else 0.92)
                        if completed:
                            complete_ts = action_ts + timedelta(minutes=rng.randint(1, 20))
                            self._emit(user, session_id, "ask_iris_action_completed", complete_ts, conversation_id, query_id,
                                       recommended_action=recommended_action, turn_number=turn)
                            task_completion_status = "completed"
                            led_to_action = led_to_action or hard
                            mapping = RECOMMENDED_ACTION_TO_PRODUCT_EVENT.get(recommended_action)
                            if mapping:
                                pe_name, workflow = mapping
                                linked_ts = complete_ts + timedelta(hours=rng.uniform(0.1, 36))
                                self.sink.emit(user, next_id("sess"), pe_name, linked_ts, workflow_name=workflow)
                        else:
                            task_completion_status = "attempted"
                    else:
                        task_completion_status = "not_taken" if hard else "not_applicable"
                else:
                    task_completion_status = "completed"

                if rng.random() < (0.12 if category in ("accounting_education", "reporting_insights", "invoicing") else 0.04):
                    self._emit(user, session_id, "ask_iris_response_copied", ts + timedelta(seconds=5), conversation_id, query_id, turn_number=turn)

                goal_p = {"completed": 0.90, "attempted": 0.30, "not_taken": 0.10, "not_applicable": 0.78}[task_completion_status]
            else:
                event_name = {"timeout": "ask_iris_timeout", "error": "ask_iris_error",
                              "low_confidence": "ask_iris_low_confidence", "unanswered": "ask_iris_unanswered_query",
                              "refused": None}.get(response_status)
                if response_status == "low_confidence":
                    self._emit(user, session_id, "ask_iris_response_generated", ts, conversation_id, query_id,
                               query_category=category, model_name=model_name, model_version=rates["version"],
                               model_latency_ms=latency_ms, input_tokens=tok_in, output_tokens=tok_out,
                               total_tokens=tok_in + tok_out, estimated_inference_cost_usd=round(input_cost + output_cost, 6),
                               response_confidence=response_confidence, response_status=response_status,
                               response_length=response_length, turn_number=turn)
                    self._emit(user, session_id, "ask_iris_low_confidence", ts + timedelta(seconds=2), conversation_id, query_id, turn_number=turn)
                elif response_status == "refused":
                    self._emit(user, session_id, "ask_iris_response_generated", ts, conversation_id, query_id,
                               query_category=category, model_name=model_name, model_version=rates["version"],
                               model_latency_ms=latency_ms, input_tokens=tok_in, output_tokens=tok_out,
                               total_tokens=tok_in + tok_out, estimated_inference_cost_usd=round(input_cost + output_cost, 6),
                               response_confidence=response_confidence, response_status=response_status,
                               response_length=rng.randint(20, 60), turn_number=turn)
                else:
                    self._emit(user, session_id, event_name, ts, conversation_id, query_id,
                               query_category=category, error_type=error_type, response_status=response_status, turn_number=turn)
                goal_p = 0.05

            user_goal_achieved = rng.random() < goal_p

            feedback_p = 0.5 if response_status not in ("answered",) else (0.45 if task_completion_status == "completed" else 0.22)
            rating = None
            if rng.random() < feedback_p:
                if response_status == "answered" and task_completion_status == "completed":
                    rating = rng.choices([3, 4, 5], weights=[0.1, 0.35, 0.55])[0]
                elif response_status == "answered":
                    rating = rng.choices([2, 3, 4], weights=[0.2, 0.5, 0.3])[0]
                else:
                    rating = rng.choices([1, 2, 3], weights=[0.55, 0.35, 0.10])[0]
                ts += timedelta(seconds=rng.randint(3, 20))
                self._emit(user, session_id, "ask_iris_response_rated", ts, conversation_id, query_id,
                           user_feedback=rating, turn_number=turn)
                if rating >= 4:
                    self._emit(user, session_id, "ask_iris_positive_feedback", ts, conversation_id, query_id, turn_number=turn)
                    had_positive = True
                elif rating <= 2:
                    self._emit(user, session_id, "ask_iris_negative_feedback", ts, conversation_id, query_id, turn_number=turn)
                    had_negative = True

            self.evaluations.append(self._make_eval(query_id, conversation_id, user, category, response_status,
                                                      response_confidence, task_completion_status, "automated"))
            human_sample_p = 0.35 if (had_negative or response_status in ("error", "low_confidence", "unanswered")) else 0.08
            if rng.random() < human_sample_p:
                self.evaluations.append(self._make_eval(query_id, conversation_id, user, category, response_status,
                                                          response_confidence, task_completion_status, "human"))

            self.costs.append(dict(
                query_id=query_id, conversation_id=conversation_id, user_id=user["user_id"],
                model_name=model_name, input_tokens=tok_in, output_tokens=tok_out, total_tokens=tok_in + tok_out,
                input_cost_usd=input_cost, output_cost_usd=output_cost, retrieval_cost_usd=retrieval_cost,
                tool_execution_cost_usd=tool_cost, infra_overhead_cost_usd=infra_cost,
                total_interaction_cost_usd=total_interaction_cost, task_completion_status=task_completion_status,
                query_category=category,
            ))
            total_tokens += tok_in + tok_out
            total_cost += total_interaction_cost

            if terminal_status is None:
                terminal_status = {
                    "answered": "activated_task_success" if task_completion_status == "completed" and params["hard_action"] else "answered_no_action",
                    "timeout": "error_abandoned", "error": "error_abandoned",
                    "low_confidence": "low_confidence", "unanswered": "unanswered", "refused": "unanswered",
                }.get(response_status, terminal_status)
            elif response_status == "answered" and task_completion_status == "completed" and params["hard_action"]:
                terminal_status = "activated_task_success"

            follow_up_p = {"deep_workflow_user": 0.46, "shallow_repeat": 0.38, "discover_and_convert": 0.33}.get(archetype, 0.24)
            if response_status != "answered" or turn >= max_turns or rng.random() > follow_up_p:
                break
            ts += timedelta(seconds=rng.randint(10, 45))
            self._emit(user, session_id, "ask_iris_follow_up_submitted", ts, conversation_id, query_id, turn_number=turn)

        self.conversations.append(dict(
            conversation_id=conversation_id, user_id=user["user_id"], account_id=user["account_id"],
            start_timestamp=start_ts.isoformat(), end_timestamp=clamp_to_window(ts).isoformat(), turn_count=turn,
            primary_query_category=categories_seen[0], categories_covered=";".join(sorted(set(categories_seen))),
            outcome=terminal_status or "answered_no_action", total_tokens=total_tokens,
            total_cost_usd=round(total_cost, 6), contains_negative_feedback=had_negative,
            contains_positive_feedback=had_positive, led_to_product_action=led_to_action,
            entry_point=entry_point,
        ))

    def _make_eval(self, query_id, conversation_id, user, category, response_status, confidence, task_completion_status, evaluator_type):
        noisy = lambda base, spread=0.12: round(min(1.0, max(0.0, rng.gauss(base, spread))), 3)
        if response_status == "answered":
            base_accuracy = (confidence or 0.8) * rng.uniform(0.95, 1.05)
        else:
            base_accuracy = 0.25
        accuracy = noisy(min(1.0, base_accuracy))
        completeness = noisy(0.75 if response_status == "answered" else 0.2)
        intent = noisy(0.85 if response_status in ("answered", "low_confidence") else 0.5)
        actionability = noisy(0.8 if task_completion_status in ("completed", "attempted") else 0.4)
        relevance = noisy(0.88)
        groundedness = noisy(min(1.0, accuracy * rng.uniform(0.9, 1.05)))
        policy_pass = rng.random() > (0.08 if category in ("business_advisory", "payroll") else 0.015)
        safety_pass = rng.random() > 0.01
        personalisation = noisy(0.8 if category not in ("product_navigation", "accounting_education", "out_of_scope") else 0.5)
        task_success = task_completion_status == "completed" if rng.random() > 0.05 else (task_completion_status != "completed")
        hallucination_flag = False
        if evaluator_type == "human":
            hallucination_flag = rng.random() < (0.08 if accuracy < 0.6 else 0.01)
        return dict(
            eval_id=next_id("eval"), query_id=query_id, conversation_id=conversation_id, user_id=user["user_id"],
            evaluator_type=evaluator_type, accuracy_score=accuracy, completeness_score=completeness,
            intent_understanding_score=intent, actionability_score=actionability, relevance_score=relevance,
            groundedness_score=groundedness, policy_compliance_pass=policy_pass, safety_pass=safety_pass,
            personalisation_score=personalisation, task_success=task_success,
            hallucination_flag=hallucination_flag if evaluator_type == "human" else "",
            query_category=category,
        )


def generate_ask_iris(users, product_sink):
    gen = AskIrisGenerator(product_sink)
    for user in users:
        gen.generate_for_user(user)
    return gen


def repair_dependency_order(sink: ProductEventSink):
    """Ask-Iris-triggered product events are injected after Layer A generation
    finishes, so a dependency already satisfied *somewhere* in the window can
    end up chronologically after a linked event that assumed it was done.
    Nudge any such straggler to just after its dependency's first occurrence.
    """
    first_ts = {}
    for row in sink.events:
        key = (row["user_id"], row["event_name"])
        if key not in first_ts or row["event_timestamp"] < first_ts[key]:
            first_ts[key] = row["event_timestamp"]

    fixed = 0
    for row in sink.events:
        deps = EVENT_DEPENDENCIES.get(row["event_name"], [])
        for dep in deps:
            dep_first = first_ts.get((row["user_id"], dep))
            if dep_first and row["event_timestamp"] < dep_first:
                new_ts = (datetime.fromisoformat(dep_first) + timedelta(minutes=rng.randint(1, 4))).isoformat()
                row["event_timestamp"] = new_ts
                fixed += 1
                key = (row["user_id"], row["event_name"])
                if new_ts < first_ts.get(key, new_ts):
                    first_ts[key] = new_ts
    return fixed


# ---------------------------------------------------------------------------
# Cohorts (adoption / activation / retention) — derived, not sampled
# ---------------------------------------------------------------------------

import pandas as pd  # noqa: E402

RETENTION_WINDOWS = [1, 7, 14, 30, 60, 90]
CHURN_GAP_DAYS = 20


def compute_user_cohorts(users, sink: ProductEventSink, air: AskIrisGenerator):
    pev_df = pd.DataFrame(sink.events)
    pev_df["ts"] = pd.to_datetime(pev_df["event_timestamp"], format="ISO8601")
    aev_df = pd.DataFrame(air.events)
    aev_df["ts"] = pd.to_datetime(aev_df["event_timestamp"], format="ISO8601")
    conv_df = pd.DataFrame(air.conversations)
    if not conv_df.empty:
        conv_df["start_ts"] = pd.to_datetime(conv_df["start_timestamp"], format="ISO8601")

    hard_actions = set(RECOMMENDED_ACTION_TO_PRODUCT_EVENT.keys())
    end_dt = datetime.combine(END_DATE, datetime.max.time())

    rows = []
    for user in users:
        uid = user["user_id"]
        u_pev = pev_df[pev_df["user_id"] == uid] if not pev_df.empty else pev_df
        u_aev = aev_df[aev_df["user_id"] == uid] if not aev_df.empty else aev_df
        u_conv = conv_df[conv_df["user_id"] == uid] if not conv_df.empty else conv_df

        discovered = bool(len(u_aev[u_aev["event_name"].isin(["ask_iris_entry_point_viewed", "ask_iris_opened"])])) if len(u_aev) else False
        opens = u_aev[u_aev["event_name"] == "ask_iris_opened"] if len(u_aev) else u_aev
        first_open = opens["ts"].min() if len(opens) else None
        queries = u_aev[u_aev["event_name"] == "ask_iris_query_submitted"] if len(u_aev) else u_aev
        first_query = queries["ts"].min() if len(queries) else None

        completions = u_aev[(u_aev["event_name"] == "ask_iris_action_completed") &
                             (u_aev["recommended_action"].isin(hard_actions))] if len(u_aev) else u_aev
        activated = bool(len(completions))
        activation_date = completions["ts"].min() if activated else None

        activation_journey_type = "never_activated"
        interactions_before_activation = 0
        days_to_activation = None
        if activated:
            days_to_activation = (activation_date - first_query).total_seconds() / 86400 if first_query is not None else None
            days_to_activation = round(days_to_activation, 2) if days_to_activation is not None else None
            act_query_id = completions.sort_values("ts").iloc[0]["query_id"]
            clar_rows = u_aev[(u_aev["query_id"] == act_query_id) & (u_aev["event_name"] == "ask_iris_clarification_requested")]
            prior_convs = u_conv[u_conv["start_ts"] < activation_date] if len(u_conv) else u_conv
            interactions_before_activation = int(len(prior_convs))
            if len(clar_rows):
                activation_journey_type = "clarification_then_success"
            elif interactions_before_activation == 0:
                activation_journey_type = "fast_single_query"
            else:
                activation_journey_type = "multi_session_before_success"

        retention = {}
        conv_dates = sorted(u_conv["start_ts"].tolist()) if len(u_conv) else []
        for n in RETENTION_WINDOWS:
            if first_query is None:
                retention[f"d{n}_retained"] = False
                retention[f"d{n}_censored"] = True
                continue
            window_end = first_query + timedelta(days=n)
            censored = window_end > end_dt
            returned = any(first_query < d <= window_end for d in conv_dates)
            retention[f"d{n}_retained"] = bool(returned)
            retention[f"d{n}_censored"] = bool(censored)

        total_queries = int(len(queries))
        total_conversations = int(len(u_conv))
        total_product_events = int(len(u_pev))

        pre_rate, post_rate, lift_pct = None, None, None
        if first_query is not None and len(u_pev):
            pre = u_pev[u_pev["ts"] < first_query]
            post = u_pev[u_pev["ts"] >= first_query]
            pre_days = max((first_query.date() - START_DATE).days, 1)
            post_days = max((END_DATE - first_query.date()).days, 1)
            pre_rate = round(len(pre) / pre_days, 3)
            post_rate = round(len(post) / post_days, 3)
            if pre_rate > 0:
                lift_pct = round((post_rate - pre_rate) / pre_rate * 100, 1)

        last_dates = []
        if len(u_pev):
            last_dates.append(u_pev["ts"].max())
        if len(u_aev):
            last_dates.append(u_aev["ts"].max())
        last_active = max(last_dates) if last_dates else None
        churned = bool(last_active is not None and (end_dt - last_active).days >= CHURN_GAP_DAYS)

        all_dates = sorted(set(d.date() for d in (u_pev["ts"].tolist() if len(u_pev) else []) + (u_aev["ts"].tolist() if len(u_aev) else [])))
        reactivated = False
        for i in range(1, len(all_dates)):
            if (all_dates[i] - all_dates[i - 1]).days >= CHURN_GAP_DAYS and (END_DATE - all_dates[i]).days >= 1:
                reactivated = True
                break

        rows.append(dict(
            user_id=uid, account_id=user["account_id"], behaviour_archetype=user["behaviour_archetype"],
            discovered_ask_iris=discovered,
            first_open_date=first_open.isoformat() if first_open is not None else "",
            first_query_date=first_query.isoformat() if first_query is not None else "",
            activated=activated,
            activation_date=activation_date.isoformat() if activation_date is not None else "",
            days_to_activation=days_to_activation if days_to_activation is not None else "",
            interactions_before_activation=interactions_before_activation,
            activation_journey_type=activation_journey_type,
            **retention,
            total_queries_90d=total_queries, total_conversations_90d=total_conversations,
            total_product_events_90d=total_product_events,
            pre_iris_product_event_rate=pre_rate if pre_rate is not None else "",
            post_iris_product_event_rate=post_rate if post_rate is not None else "",
            engagement_lift_pct=lift_pct if lift_pct is not None else "",
            last_active_date=last_active.date().isoformat() if last_active is not None else "",
            churned_flag=churned, reactivated_flag=reactivated,
        ))
    return rows


EVENT_TAXONOMY_ROWS = []
for name, spec in PRODUCT_EVENT_SPECS.items():
    EVENT_TAXONOMY_ROWS.append(dict(
        layer="A_product", event_name=name, category=spec["area"],
        description=f"MYOB Business product event: {name.replace('_', ' ')}",
        key_properties="user_id;account_id;session_id;event_timestamp;product_area;feature_name;workflow_name;device_type;subscription_tier;customer_segment;success_status;duration_seconds;source_channel",
        triggers_when=f"User performs the '{name.replace('_', ' ')}' action in product area '{spec['area']}'",
    ))

_ASK_IRIS_EVENT_DESCRIPTIONS = {
    "ask_iris_entry_point_viewed": "User's screen renders the persistent Ask Iris entry point (impression, not click)",
    "ask_iris_opened": "User clicks into the Ask Iris chat panel",
    "ask_iris_first_use": "The user's first-ever conversation with Ask Iris begins",
    "ask_iris_suggestion_clicked": "User clicks a suggested/example prompt rather than typing their own",
    "ask_iris_query_submitted": "User submits a question (one row per turn within a conversation)",
    "ask_iris_clarification_requested": "Ask Iris asks a clarifying question before answering",
    "ask_iris_clarification_provided": "User answers the clarifying question",
    "ask_iris_response_generated": "Ask Iris produces a response (carries model/cost/confidence properties)",
    "ask_iris_response_viewed": "User views the generated response",
    "ask_iris_follow_up_submitted": "User asks a follow-up question in the same conversation",
    "ask_iris_response_rated": "User rates the response 1-5",
    "ask_iris_positive_feedback": "Derived from a rating of 4-5",
    "ask_iris_negative_feedback": "Derived from a rating of 1-2",
    "ask_iris_response_copied": "User copies the response text",
    "ask_iris_action_recommended": "Ask Iris's response includes a recommended next step",
    "ask_iris_action_started": "User begins carrying out the recommended next step in the core product",
    "ask_iris_action_completed": "The recommended next step is confirmed complete via the matching Layer A product event",
    "ask_iris_error": "Ask Iris failed to generate a response (model/platform error)",
    "ask_iris_timeout": "Ask Iris did not respond within the expected time",
    "ask_iris_low_confidence": "Ask Iris generated a response but flagged low confidence",
    "ask_iris_unanswered_query": "Ask Iris could not answer the question at all",
    "ask_iris_session_abandoned": "User abandoned the conversation after being asked to clarify",
}
for name, desc in _ASK_IRIS_EVENT_DESCRIPTIONS.items():
    EVENT_TAXONOMY_ROWS.append(dict(
        layer="B_ask_iris", event_name=name, category="ask_iris_lifecycle", description=desc,
        key_properties="query_id;conversation_id;user_id;account_id;session_id;event_timestamp;query_category;query_intent;query_complexity;user_persona;business_segment;entry_point;product_context;model_name;model_version;model_latency_ms;input_tokens;output_tokens;total_tokens;estimated_inference_cost_usd;response_confidence;clarification_required;clarification_count;response_status;error_type;user_feedback;data_sources_referenced;recommended_action;action_taken;task_completion_status;user_goal_achieved",
        triggers_when=desc,
    ))


CSV_SCHEMAS = {
    "users.csv": ["user_id", "account_id", "user_role", "customer_segment", "industry", "employee_count",
                  "accounting_experience", "myob_tenure_months", "subscription_tier", "ai_familiarity",
                  "baseline_engagement", "primary_jtbd", "behaviour_archetype", "ask_iris_adoption_propensity",
                  "is_new_signup", "signup_date", "device_primary", "region", "timezone", "weekend_worker"],
    "accounts.csv": ["account_id", "business_name", "industry", "customer_segment", "subscription_tier",
                      "employee_count", "uses_external_accountant", "primary_region"],
}


def write_csv(path, rows, columns=None):
    if not rows:
        columns = columns or []
    else:
        columns = columns or list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    accounts, users = generate_users_and_accounts()
    sink = generate_product_events(users)
    air = generate_ask_iris(users, sink)
    repaired = repair_dependency_order(sink)
    if repaired:
        print(f"repair_dependency_order: fixed {repaired} straggler event(s)")
    cohort_rows = compute_user_cohorts(users, sink, air)

    write_csv(DATA_DIR / "accounts.csv", accounts, CSV_SCHEMAS["accounts.csv"])
    write_csv(DATA_DIR / "users.csv", users, CSV_SCHEMAS["users.csv"])

    product_cols = ["event_id", "user_id", "account_id", "session_id", "event_name", "event_timestamp",
                     "product_area", "feature_name", "workflow_name", "device_type", "subscription_tier",
                     "customer_segment", "success_status", "duration_seconds", "source_channel"]
    sink.events.sort(key=lambda r: r["event_timestamp"])
    write_csv(DATA_DIR / "product_events.csv", sink.events, product_cols)

    ask_iris_cols = ["event_id", "conversation_id", "query_id", "user_id", "account_id", "session_id",
                      "event_name", "event_timestamp", "query_category", "query_intent", "query_complexity",
                      "user_persona", "business_segment", "entry_point", "product_context", "feature_context",
                      "query_length", "response_length", "model_name", "model_version", "model_latency_ms",
                      "time_to_first_token_ms", "input_tokens", "output_tokens", "total_tokens",
                      "estimated_inference_cost_usd", "response_confidence", "clarification_required",
                      "clarification_count", "response_status", "error_type", "user_feedback",
                      "data_sources_referenced", "recommended_action", "action_taken", "task_completion_status",
                      "user_goal_achieved", "device_type", "turn_number"]
    air.events.sort(key=lambda r: r["event_timestamp"])
    write_csv(DATA_DIR / "ask_iris_events.csv", air.events, ask_iris_cols)

    eval_cols = ["eval_id", "query_id", "conversation_id", "user_id", "evaluator_type", "query_category",
                  "accuracy_score", "completeness_score", "intent_understanding_score", "actionability_score",
                  "relevance_score", "groundedness_score", "policy_compliance_pass", "safety_pass",
                  "personalisation_score", "task_success", "hallucination_flag"]
    write_csv(DATA_DIR / "ask_iris_evaluations.csv", air.evaluations, eval_cols)

    cost_cols = ["query_id", "conversation_id", "user_id", "model_name", "query_category", "input_tokens",
                  "output_tokens", "total_tokens", "input_cost_usd", "output_cost_usd", "retrieval_cost_usd",
                  "tool_execution_cost_usd", "infra_overhead_cost_usd", "total_interaction_cost_usd",
                  "task_completion_status"]
    write_csv(DATA_DIR / "ask_iris_costs.csv", air.costs, cost_cols)

    conv_cols = ["conversation_id", "user_id", "account_id", "start_timestamp", "end_timestamp", "turn_count",
                  "primary_query_category", "categories_covered", "outcome", "total_tokens", "total_cost_usd",
                  "contains_negative_feedback", "contains_positive_feedback", "led_to_product_action", "entry_point"]
    air.conversations.sort(key=lambda r: r["start_timestamp"])
    write_csv(DATA_DIR / "conversations.csv", air.conversations, conv_cols)

    cohort_cols = ["user_id", "account_id", "behaviour_archetype", "discovered_ask_iris", "first_open_date",
                    "first_query_date", "activated", "activation_date", "days_to_activation",
                    "interactions_before_activation", "activation_journey_type"] + \
                   [f"d{n}_retained" for n in RETENTION_WINDOWS] + [f"d{n}_censored" for n in RETENTION_WINDOWS] + \
                   ["total_queries_90d", "total_conversations_90d", "total_product_events_90d",
                    "pre_iris_product_event_rate", "post_iris_product_event_rate", "engagement_lift_pct",
                    "last_active_date", "churned_flag", "reactivated_flag"]
    write_csv(DATA_DIR / "user_cohorts.csv", cohort_rows, cohort_cols)

    taxonomy_cols = ["layer", "event_name", "category", "description", "key_properties", "triggers_when"]
    write_csv(DATA_DIR / "event_taxonomy.csv", EVENT_TAXONOMY_ROWS, taxonomy_cols)

    print(f"accounts={len(accounts)} users={len(users)}")
    print(f"product_events={len(sink.events)}")
    print(f"ask_iris_events={len(air.events)} evaluations={len(air.evaluations)} costs={len(air.costs)} conversations={len(air.conversations)}")
    print(f"user_cohorts={len(cohort_rows)} event_taxonomy_rows={len(EVENT_TAXONOMY_ROWS)}")
    print(f"TOTAL layer A + B events = {len(sink.events) + len(air.events)}")


if __name__ == "__main__":
    main()
