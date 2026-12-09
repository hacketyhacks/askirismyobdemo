"""Backfill the synthetic dataset into Amplitude via the Batch Event Upload API.

This targets the *classic* event-based Amplitude API (https://api2.amplitude.com/batch),
which is the correct tool for backfilling a historical dataset. Amplitude's newer
"Agent Analytics" SDK wraps *live* LLM calls as they happen and isn't designed for
bulk historical import — see docs/09_amplitude_setup_guide.md for the distinction.

Usage:
    AMPLITUDE_API_KEY=xxxx python scripts/amplitude_upload.py            # uploads
    python scripts/amplitude_upload.py --dry-run                        # no network calls

Requires: requests (pip install requests), or falls back to urllib if unavailable.
"""
import argparse
import csv
import json
import os
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
BATCH_ENDPOINT = "https://api2.amplitude.com/batch"
EU_BATCH_ENDPOINT = "https://api.eu.amplitude.com/batch"
MAX_EVENTS_PER_REQUEST = 2000
SLEEP_BETWEEN_BATCHES_SEC = 0.3


def load_csv(name):
    with open(DATA_DIR / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def to_epoch_ms(iso_ts):
    if not iso_ts:
        return None
    return int(datetime.fromisoformat(iso_ts).timestamp() * 1000)


def build_user_property_lookup():
    users = {u["user_id"]: u for u in load_csv("users.csv")}
    accounts = {a["account_id"]: a for a in load_csv("accounts.csv")}
    props = {}
    for uid, u in users.items():
        acct = accounts.get(u["account_id"], {})
        props[uid] = {
            "customer_segment": u["customer_segment"],
            "industry": u["industry"],
            "subscription_tier": u["subscription_tier"],
            "employee_count": u["employee_count"],
            "accounting_experience": u["accounting_experience"],
            "myob_tenure_months": u["myob_tenure_months"],
            "ai_familiarity": u["ai_familiarity"],
            "baseline_engagement": u["baseline_engagement"],
            "behaviour_archetype": u["behaviour_archetype"],
            "user_role": u["user_role"],
            "device_primary": u["device_primary"],
            "uses_external_accountant": acct.get("uses_external_accountant", ""),
        }
    return props


def build_amplitude_events(rows, user_props, source):
    events = []
    for row in rows:
        ts = to_epoch_ms(row.get("event_timestamp"))
        if ts is None:
            continue
        event_props = {k: v for k, v in row.items()
                        if k not in ("event_id", "user_id", "account_id", "event_timestamp") and v != ""}
        events.append({
            "user_id": row["user_id"],
            "event_type": row["event_name"],
            "time": ts,
            "event_properties": event_props,
            "user_properties": user_props.get(row["user_id"], {}),
            "insert_id": row.get("event_id") or str(uuid.uuid4()),
            "event_id": None,
            "platform": "simulation",
            "app_version": "ask-iris-analytics-sim/1.0",
            "data_source": source,
        })
    return events


def chunked(seq, size):
    for i in range(0, len(seq), size):
        yield seq[i:i + size]


def send_batch(api_key, events, endpoint, dry_run):
    payload = {"api_key": api_key, "events": events}
    body = json.dumps(payload).encode("utf-8")
    if dry_run:
        print(f"[dry-run] would POST {len(events)} events ({len(body) / 1024:.1f} KB) to {endpoint}")
        return
    try:
        import requests
        resp = requests.post(endpoint, data=body, headers={"Content-Type": "application/json"})
        print(resp.status_code, resp.text[:300])
        resp.raise_for_status()
    except ImportError:
        import urllib.request
        req = urllib.request.Request(endpoint, data=body, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req) as resp:
            print(resp.status, resp.read()[:300])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Build payloads but don't send them")
    parser.add_argument("--eu", action="store_true", help="Use the EU-residency endpoint")
    parser.add_argument("--limit", type=int, default=None, help="Only upload the first N events per file (testing)")
    args = parser.parse_args()

    api_key = os.environ.get("AMPLITUDE_API_KEY")
    if not api_key and not args.dry_run:
        print("AMPLITUDE_API_KEY is not set. Re-run with --dry-run to validate the payload shape, "
              "or export AMPLITUDE_API_KEY=... to actually upload.", file=sys.stderr)
        sys.exit(1)

    endpoint = EU_BATCH_ENDPOINT if args.eu else BATCH_ENDPOINT
    user_props = build_user_property_lookup()

    for filename, source in [("product_events.csv", "myob_product"), ("ask_iris_events.csv", "ask_iris")]:
        rows = load_csv(filename)
        if args.limit:
            rows = rows[:args.limit]
        events = build_amplitude_events(rows, user_props, source)
        print(f"{filename}: {len(events)} events to upload")
        for batch in chunked(events, MAX_EVENTS_PER_REQUEST):
            send_batch(api_key, batch, endpoint, args.dry_run)
            if not args.dry_run:
                time.sleep(SLEEP_BETWEEN_BATCHES_SEC)

    print("Done. ask_iris_evaluations.csv / ask_iris_costs.csv / conversations.csv / user_cohorts.csv "
          "are reference tables for offline analysis (joins on query_id / conversation_id / user_id) — "
          "they are not uploaded as events. See docs/09_amplitude_setup_guide.md.")


if __name__ == "__main__":
    main()
