"""QA checks for the synthetic dataset in data/. Run after generate_dataset.py.

Exits non-zero if any check fails. Mirrors the checklist in docs/07_qa_and_validation.md
and brief section 15.
"""
import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
WINDOW_LENGTH_DAYS = 90


def _parse_end_date():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--end-date", type=str, default=None,
                         help="Last day of the dataset's 90-day window, YYYY-MM-DD. "
                              "Must match the --end-date (or default) used for generate_dataset.py. "
                              "Defaults to yesterday.")
    args, _ = parser.parse_known_args()
    if args.end_date:
        return date.fromisoformat(args.end_date)
    return date.today() - timedelta(days=1)


END_DATE = _parse_end_date()
START_DATE = END_DATE - timedelta(days=WINDOW_LENGTH_DAYS - 1)

failures = []
warnings = []


def check(label, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {label}" + (f" — {detail}" if detail and not condition else ""))
    if not condition:
        failures.append(label)


def warn(label, condition, detail=""):
    if not condition:
        print(f"[WARN] {label} — {detail}")
        warnings.append(label)


def main():
    users = pd.read_csv(DATA_DIR / "users.csv")
    accounts = pd.read_csv(DATA_DIR / "accounts.csv")
    product = pd.read_csv(DATA_DIR / "product_events.csv")
    ask_iris = pd.read_csv(DATA_DIR / "ask_iris_events.csv")
    evals = pd.read_csv(DATA_DIR / "ask_iris_evaluations.csv")
    costs = pd.read_csv(DATA_DIR / "ask_iris_costs.csv")
    convs = pd.read_csv(DATA_DIR / "conversations.csv")
    cohorts = pd.read_csv(DATA_DIR / "user_cohorts.csv")
    taxonomy = pd.read_csv(DATA_DIR / "event_taxonomy.csv")

    check("~100 distinct users", 95 <= users["user_id"].nunique() <= 105, f"got {users['user_id'].nunique()}")
    check("users.csv has no duplicate user_id", users["user_id"].is_unique)
    check("accounts.csv has no duplicate account_id", accounts["account_id"].is_unique)

    total_events = len(product) + len(ask_iris)
    check("total event volume in 25k-65k range", 25_000 <= total_events <= 65_000, f"got {total_events}")

    check("every product_events.user_id exists in users.csv",
          product["user_id"].isin(users["user_id"]).all())
    check("every product_events.account_id exists in accounts.csv",
          product["account_id"].isin(accounts["account_id"]).all())
    check("every ask_iris_events.user_id exists in users.csv",
          ask_iris["user_id"].isin(users["user_id"]).all())
    check("every ask_iris_evaluations.query_id exists in ask_iris_costs.query_id",
          evals["query_id"].isin(costs["query_id"]).all())
    check("every ask_iris_costs.conversation_id exists in conversations.csv",
          costs["conversation_id"].isin(convs["conversation_id"]).all())
    check("every conversations.user_id exists in users.csv",
          convs["user_id"].isin(users["user_id"]).all())
    check("every user_cohorts.user_id matches users.csv 1:1",
          set(cohorts["user_id"]) == set(users["user_id"]))

    pev_ts = pd.to_datetime(product["event_timestamp"], format="ISO8601")
    aev_ts = pd.to_datetime(ask_iris["event_timestamp"], format="ISO8601")
    check("all product_events timestamps within window",
          (pev_ts.dt.date >= START_DATE).all() and (pev_ts.dt.date <= END_DATE).all(),
          f"range {pev_ts.min()} .. {pev_ts.max()}")
    check("all ask_iris_events timestamps within window",
          (aev_ts.dt.date >= START_DATE).all() and (aev_ts.dt.date <= END_DATE).all(),
          f"range {aev_ts.min()} .. {aev_ts.max()}")

    check("no duplicate event_id in product_events", product["event_id"].is_unique)
    check("no duplicate event_id in ask_iris_events", ask_iris["event_id"].is_unique)

    merged = costs.merge(ask_iris[ask_iris["event_name"] == "ask_iris_response_generated"][["query_id", "estimated_inference_cost_usd"]],
                          on="query_id", how="left", suffixes=("_cost", "_event"))
    recon = (merged["input_cost_usd"] + merged["output_cost_usd"] - merged["estimated_inference_cost_usd"]).abs()
    check("cost reconciliation: input+output cost == event-level estimated_inference_cost_usd",
          (recon.dropna() < 1e-6).all(), f"max diff {recon.max()}")

    total_cost_calc = (costs["input_cost_usd"] + costs["output_cost_usd"] + costs["retrieval_cost_usd"] +
                        costs["tool_execution_cost_usd"] + costs["infra_overhead_cost_usd"])
    check("total_interaction_cost_usd reconciles with its components",
          ((costs["total_interaction_cost_usd"] - total_cost_calc).abs() < 1e-6).all())

    for seq_name, dep_event in [
        ("bank_reconciliation_completed", "bank_transaction_imported"),
        ("invoice_sent", "invoice_created"),
        ("payroll_run_completed", "payroll_run_started"),
    ]:
        sub = product[product["event_name"].isin([seq_name, dep_event])].sort_values("event_timestamp")
        bad_users = []
        for uid, grp in sub.groupby("user_id"):
            seen_dep = False
            for _, row in grp.iterrows():
                if row["event_name"] == dep_event:
                    seen_dep = True
                elif row["event_name"] == seq_name and not seen_dep:
                    bad_users.append(uid)
        check(f"'{seq_name}' never precedes '{dep_event}' for any user", len(bad_users) == 0, f"{len(bad_users)} violations")

    rt_cols = [c for c in cohorts.columns if c.endswith("_retained")]
    for col in rt_cols:
        check(f"{col} is boolean-valued", cohorts[col].isin([True, False]).all())

    check("activated users all have a non-null activation_date",
          cohorts.loc[cohorts["activated"] == True, "activation_date"].notna().all())
    check("activation respects first_query_date <= activation_date",
          (pd.to_datetime(cohorts.loc[cohorts["activated"] == True, "activation_date"], format="ISO8601") >=
           pd.to_datetime(cohorts.loc[cohorts["activated"] == True, "first_query_date"], format="ISO8601")).all())

    check("event_taxonomy.csv covers every event_name used in product_events",
          set(product["event_name"]).issubset(set(taxonomy.loc[taxonomy["layer"] == "A_product", "event_name"])))
    check("event_taxonomy.csv covers every event_name used in ask_iris_events",
          set(ask_iris["event_name"]).issubset(set(taxonomy.loc[taxonomy["layer"] == "B_ask_iris", "event_name"])))

    query_cats = ask_iris.loc[ask_iris["event_name"] == "ask_iris_query_submitted", "query_category"]
    check("at least 8 distinct query categories observed", query_cats.nunique() >= 8, f"got {query_cats.nunique()}")

    check("at least 5 behaviour archetypes observed", users["behaviour_archetype"].nunique() >= 5)

    check("evaluations contain both automated and human evaluator_type",
          set(evals["evaluator_type"]) == {"automated", "human"})
    human_share = (evals["evaluator_type"] == "human").mean()
    warn("human eval share roughly 8-20%", 0.06 <= human_share <= 0.22, f"got {human_share:.1%}")

    print(f"\n{len(failures)} check(s) failed, {len(warnings)} warning(s).")
    print(f"Row counts: users={len(users)} accounts={len(accounts)} product_events={len(product)} "
          f"ask_iris_events={len(ask_iris)} evaluations={len(evals)} costs={len(costs)} "
          f"conversations={len(convs)} user_cohorts={len(cohorts)} event_taxonomy={len(taxonomy)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
