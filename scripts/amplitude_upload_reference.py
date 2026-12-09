"""Push the reference/rollup CSVs into Amplitude as queryable data.

`amplitude_upload.py` intentionally does NOT upload ask_iris_evaluations.csv,
ask_iris_costs.csv, conversations.csv, or user_cohorts.csv as raw Stream events —
doing so would double-count against the real Layer A/B event stream and corrupt
funnels built on it (see docs/09_amplitude_setup_guide.md).

This script makes that same data usable *inside* Amplitude without that risk, via
the two mechanisms Amplitude actually supports for this kind of derived/rollup data
on a self-serve plan (no warehouse connector required):

1. user_cohorts.csv -> Identify API (https://.../identify). Sets user properties
   (activation flag, retention flags, engagement lift, archetype, etc.) with NO
   event emitted — just enriches every user's profile so any chart can be
   segmented/filtered by these derived fields. This is the Amplitude-native fit
   for "one row per user" data.

2. ask_iris_evaluations.csv, ask_iris_costs.csv, conversations.csv -> three new,
   clearly-named analysis event types (ai_evaluation_recorded, ai_cost_recorded,
   ai_conversation_summary), one event per row, carrying every column as an event
   property. These are distinct event *types* from the Layer A/B interaction
   stream, so they will not appear in — or pollute — funnels/retention built on
   `ask_iris_*` or product events unless an analyst deliberately selects them.
   This is the standard workaround for joined/derived tables on self-serve
   Amplitude (no Amplitude Data warehouse connection available): you still need
   query_id / conversation_id / user_id property filters to join back to the raw
   stream in a chart, same as you would with a SQL join.

Usage:
    AMPLITUDE_API_KEY=xxxx python scripts/amplitude_upload_reference.py
    python scripts/amplitude_upload_reference.py --dry-run
    python scripts/amplitude_upload_reference.py --limit 50   # testing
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
IDENTIFY_ENDPOINT = "https://api2.amplitude.com/identify"
EU_BATCH_ENDPOINT = "https://api.eu.amplitude.com/batch"
EU_IDENTIFY_ENDPOINT = "https://api.eu.amplitude.com/identify"
MAX_EVENTS_PER_REQUEST = 2000
MAX_IDENTIFIES_PER_REQUEST = 1000
SLEEP_BETWEEN_BATCHES_SEC = 0.3


def load_csv(name):
    with open(DATA_DIR / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def to_epoch_ms(iso_ts):
    if not iso_ts:
        return None
    return int(datetime.fromisoformat(iso_ts).timestamp() * 1000)


def chunked(seq, size):
    for i in range(0, len(seq), size):
        yield seq[i:i + size]


def post_form(endpoint, fields, dry_run, label):
    """/identify takes form-encoded fields (api_key, identification=<json array>)."""
    if dry_run:
        n = fields.get("_count", "?")
        print(f"[dry-run] would POST {n} items to {endpoint} ({label})")
        return
    import requests
    resp = requests.post(endpoint, data={k: v for k, v in fields.items() if k != "_count"})
    print(resp.status_code, resp.text[:300])
    resp.raise_for_status()


def post_json_batch(endpoint, api_key, events, dry_run, label):
    """/batch takes a raw JSON body: {"api_key": ..., "events": [...]}."""
    if dry_run:
        print(f"[dry-run] would POST {len(events)} events to {endpoint} ({label})")
        return
    import requests
    body = json.dumps({"api_key": api_key, "events": events}).encode("utf-8")
    resp = requests.post(endpoint, data=body, headers={"Content-Type": "application/json"})
    print(resp.status_code, resp.text[:300])
    resp.raise_for_status()


def build_timestamp_lookups():
    """query_id -> event_timestamp, conversation_id -> start_timestamp, from the already-uploaded raw events."""
    query_ts, conv_ts = {}, {}
    for row in load_csv("ask_iris_events.csv"):
        if row.get("query_id"):
            query_ts.setdefault(row["query_id"], row["event_timestamp"])
        if row.get("conversation_id"):
            conv_ts.setdefault(row["conversation_id"], row["event_timestamp"])
    for row in load_csv("conversations.csv"):
        conv_ts[row["conversation_id"]] = row["start_timestamp"]
    return query_ts, conv_ts


def resolve_ts(row, query_ts, conv_ts):
    qid = row.get("query_id")
    if qid and qid in query_ts:
        return query_ts[qid]
    cid = row.get("conversation_id")
    if cid and cid in conv_ts:
        return conv_ts[cid]
    return None


def build_event(row, event_name, ts_field_override, source):
    props = {k: v for k, v in row.items() if v != ""}
    ts = ts_field_override
    return {
        "user_id": row["user_id"],
        "event_type": event_name,
        "time": ts,
        "event_properties": props,
        "insert_id": f"{event_name}_{row.get('eval_id') or row.get('query_id') or row.get('conversation_id') or uuid.uuid4()}",
        "platform": "simulation",
        "app_version": "ask-iris-analytics-sim/1.0",
        "data_source": source,
    }


def upload_evaluations(api_key, endpoint, query_ts, conv_ts, dry_run, limit):
    rows = load_csv("ask_iris_evaluations.csv")
    if limit:
        rows = rows[:limit]
    events = []
    skipped = 0
    for row in rows:
        ts = resolve_ts(row, query_ts, conv_ts)
        if ts is None:
            skipped += 1
            continue
        events.append(build_event(row, "ai_evaluation_recorded", to_epoch_ms(ts), "ask_iris_reference_analysis"))
    print(f"ask_iris_evaluations.csv: {len(events)} events to upload ({skipped} skipped, no timestamp join)")
    for batch in chunked(events, MAX_EVENTS_PER_REQUEST):
        post_json_batch(endpoint, api_key, batch, dry_run, "evaluations")
        if not dry_run:
            time.sleep(SLEEP_BETWEEN_BATCHES_SEC)


def upload_costs(api_key, endpoint, query_ts, conv_ts, dry_run, limit):
    rows = load_csv("ask_iris_costs.csv")
    if limit:
        rows = rows[:limit]
    events = []
    skipped = 0
    for row in rows:
        ts = resolve_ts(row, query_ts, conv_ts)
        if ts is None:
            skipped += 1
            continue
        events.append(build_event(row, "ai_cost_recorded", to_epoch_ms(ts), "ask_iris_reference_analysis"))
    print(f"ask_iris_costs.csv: {len(events)} events to upload ({skipped} skipped, no timestamp join)")
    for batch in chunked(events, MAX_EVENTS_PER_REQUEST):
        post_json_batch(endpoint, api_key, batch, dry_run, "costs")
        if not dry_run:
            time.sleep(SLEEP_BETWEEN_BATCHES_SEC)


def upload_conversations(api_key, endpoint, dry_run, limit):
    rows = load_csv("conversations.csv")
    if limit:
        rows = rows[:limit]
    events = []
    for row in rows:
        ts = row.get("end_timestamp") or row.get("start_timestamp")
        events.append(build_event(row, "ai_conversation_summary", to_epoch_ms(ts), "ask_iris_reference_analysis"))
    print(f"conversations.csv: {len(events)} events to upload")
    for batch in chunked(events, MAX_EVENTS_PER_REQUEST):
        post_json_batch(endpoint, api_key, batch, dry_run, "conversations")
        if not dry_run:
            time.sleep(SLEEP_BETWEEN_BATCHES_SEC)


def upload_user_cohorts(api_key, identify_endpoint, dry_run, limit):
    rows = load_csv("user_cohorts.csv")
    if limit:
        rows = rows[:limit]
    identifications = []
    for row in rows:
        props = {k: v for k, v in row.items() if k != "user_id" and v != ""}
        identifications.append({"user_id": row["user_id"], "user_properties": props})
    print(f"user_cohorts.csv: {len(identifications)} user-property updates (Identify API, no events emitted)")
    for batch in chunked(identifications, MAX_IDENTIFIES_PER_REQUEST):
        post_form(identify_endpoint, {"api_key": api_key, "identification": json.dumps(batch), "_count": len(batch)}, dry_run, "user_cohorts")
        if not dry_run:
            time.sleep(SLEEP_BETWEEN_BATCHES_SEC)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--eu", action="store_true")
    parser.add_argument("--limit", type=int, default=None, help="Only upload the first N rows per file (testing)")
    args = parser.parse_args()

    api_key = os.environ.get("AMPLITUDE_API_KEY")
    if not api_key and not args.dry_run:
        print("AMPLITUDE_API_KEY is not set. Re-run with --dry-run, or export AMPLITUDE_API_KEY=...", file=sys.stderr)
        sys.exit(1)

    batch_endpoint = EU_BATCH_ENDPOINT if args.eu else BATCH_ENDPOINT
    identify_endpoint = EU_IDENTIFY_ENDPOINT if args.eu else IDENTIFY_ENDPOINT

    query_ts, conv_ts = build_timestamp_lookups()

    upload_user_cohorts(api_key, identify_endpoint, args.dry_run, args.limit)
    upload_conversations(api_key, batch_endpoint, args.dry_run, args.limit)
    upload_evaluations(api_key, batch_endpoint, query_ts, conv_ts, args.dry_run, args.limit)
    upload_costs(api_key, batch_endpoint, query_ts, conv_ts, args.dry_run, args.limit)

    print("Done. User properties set via Identify; evaluations/costs/conversations uploaded as "
          "ai_evaluation_recorded / ai_cost_recorded / ai_conversation_summary events — distinct "
          "types from the Layer A/B interaction stream, joinable via query_id/conversation_id/user_id.")


if __name__ == "__main__":
    main()
