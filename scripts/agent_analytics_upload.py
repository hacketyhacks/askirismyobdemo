"""Backfill the synthetic Ask Iris conversations into Amplitude's Agent Analytics
product (Monitor / Sessions / Evaluators), not just regular Amplitude.

Agent Analytics is a SEPARATE event taxonomy from classic Amplitude events: it only
recognizes a specific set of "[Agent] ..." event types and properties (documented at
https://amplitude.com/docs/amplitude-ai/agent-analytics/taxonomy), normally emitted
live by Amplitude's Agent SDK as it wraps an LLM call. Amplitude's own FAQ confirms
you can emit these events yourself — via track() or a direct HTTP POST — and they
will be sessionized and enriched the same way as SDK-generated ones. The endpoint
for hand-built events is the newer HTTP API (https://api2.amplitude.com/2/httpapi),
NOT the classic /batch endpoint used by amplitude_upload.py.

IMPORTANT CAVEATS (undocumented / inherent to this being a historical backfill):
- Amplitude does not document how backfilled (non-live) timestamps interact with
  the 30-minute session-idle clock or Agent Analytics' session-record generation.
  We send an explicit "[Agent] Session End" event per conversation specifically to
  avoid relying on that idle timer.
- This dataset's conversation text (ask_iris_events.csv's query_text/response_text
  columns, used below for `$llm_message`) is fabricated, not a real MYOB transcript
  -- MYOB has not published real Ask Iris conversations. It's grounded in two
  things: the verified facts in docs/01_research_summary.md about what Ask Iris
  actually answers, and a hands-on session actually using Ask Iris in a live MYOB
  Business file (see research summary section 2.2) to capture its real response
  style, refusal wording, and report/help-article link patterns. So it reads like
  Ask Iris, but it is still synthetic -- LLM-as-judge evaluators you configure in
  Amplitude will be judging fabricated text, not a real conversation. Fine for
  exploring the Monitor/Sessions/Evaluators UI; say so if you show this to anyone
  as a "quality" result.
- Evaluators do not score retroactively/automatically — after this backfill, go to
  Agent Analytics -> Evaluators -> Runs and trigger a run against the uploaded
  sessions.

Maps:
  ask_iris_query_submitted / ask_iris_follow_up_submitted -> "[Agent] User Message"
  ask_iris_response_generated                              -> "[Agent] AI Response"
  ask_iris_response_rated (user_feedback 1-5)              -> "[Agent] Score"
  ask_iris_action_started + ask_iris_action_completed pair -> "[Agent] Tool Call"
  conversations.csv (one row per conversation)             -> "[Agent] Session End"

Usage:
    AMPLITUDE_API_KEY=xxxx python scripts/agent_analytics_upload.py
    python scripts/agent_analytics_upload.py --dry-run --limit 20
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
HTTP_API_ENDPOINT = "https://api2.amplitude.com/2/httpapi"
EU_HTTP_API_ENDPOINT = "https://api.eu.amplitude.com/2/httpapi"
MAX_EVENTS_PER_REQUEST = 1000
SLEEP_BETWEEN_BATCHES_SEC = 0.3
AGENT_ID = "ask_iris_copilot"

ABANDON_OUTCOMES = {"clarification_abandoned", "error_abandoned"}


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


def synthetic_user_text(row):
    text = row.get("query_text")
    if text:
        return text
    # Fallback for any row generated before query_text existed in the CSV.
    return (f"[SIMULATED - no transcript text] User query — category: {row.get('query_category', 'unknown')}, "
            f"intent: {row.get('query_intent', 'unknown')}, complexity: {row.get('query_complexity', 'unknown')}")


def synthetic_response_text(row):
    text = row.get("response_text")
    if text:
        return text
    return (f"[SIMULATED - no transcript text] Response — category: {row.get('query_category', 'unknown')}, "
            f"confidence: {row.get('response_confidence', 'unknown')}, status: {row.get('response_status', 'unknown')}")


def build_user_message(row):
    return {
        "event_type": "[Agent] User Message",
        "user_id": row["user_id"],
        "time": to_epoch_ms(row["event_timestamp"]),
        "insert_id": f"agentmsg_{row['event_id']}",
        "event_properties": {
            "[Agent] Session ID": row["conversation_id"],
            "[Agent] Agent ID": AGENT_ID,
            "[Agent] Turn ID": int(row["turn_number"]) if row.get("turn_number") else None,
            "[Agent] Message ID": row["event_id"],
            "[Agent] Message Source": "user",
            "$llm_message": {"text": synthetic_user_text(row)},
            "[Agent] Context": json.dumps({
                "query_category": row.get("query_category"),
                "query_intent": row.get("query_intent"),
                "query_complexity": row.get("query_complexity"),
                "entry_point": row.get("entry_point"),
            }),
        },
    }


def build_ai_response(row):
    is_error = row.get("response_status") not in (None, "", "answered")
    props = {
        "[Agent] Session ID": row["conversation_id"],
        "[Agent] Agent ID": AGENT_ID,
        "[Agent] Turn ID": int(row["turn_number"]) if row.get("turn_number") else None,
        "[Agent] Message ID": row["event_id"],
        "[Agent] Message Source": "agent",
        "[Agent] Model Name": row.get("model_name") or "unknown",
        "[Agent] Provider": "myob",
        "[Agent] Input Tokens": int(row["input_tokens"]) if row.get("input_tokens") else None,
        "[Agent] Output Tokens": int(row["output_tokens"]) if row.get("output_tokens") else None,
        "[Agent] Total Tokens": int(row["total_tokens"]) if row.get("total_tokens") else 0,
        "[Agent] Cost USD": float(row["estimated_inference_cost_usd"]) if row.get("estimated_inference_cost_usd") else None,
        "[Agent] Latency Ms": int(float(row["model_latency_ms"])) if row.get("model_latency_ms") else 0,
        "[Agent] TTFB Ms": int(float(row["time_to_first_token_ms"])) if row.get("time_to_first_token_ms") else None,
        "[Agent] Finish Reason": row.get("response_status") or "unknown",
        "[Agent] Is Error": is_error,
        "$llm_message": {"text": synthetic_response_text(row)},
    }
    if is_error:
        props["[Agent] Error Message"] = row.get("response_status") or "error"
    return {
        "event_type": "[Agent] AI Response",
        "user_id": row["user_id"],
        "time": to_epoch_ms(row["event_timestamp"]),
        "insert_id": f"agentresp_{row['event_id']}",
        "event_properties": {k: v for k, v in props.items() if v is not None},
    }


def build_score(row):
    try:
        value = float(row["user_feedback"])
    except (KeyError, ValueError):
        return None
    return {
        "event_type": "[Agent] Score",
        "user_id": row["user_id"],
        "time": to_epoch_ms(row["event_timestamp"]),
        "insert_id": f"agentscore_{row['event_id']}",
        "event_properties": {
            "[Agent] Session ID": row["conversation_id"],
            "[Agent] Agent ID": AGENT_ID,
            "[Agent] Score Name": "user-feedback",
            "[Agent] Score Value": value,
            "[Agent] Target ID": row["query_id"],
            "[Agent] Target Type": "message",
            "[Agent] Evaluation Source": "user",
        },
    }


def build_tool_calls(rows):
    started = {}
    events = []
    for row in rows:
        key = (row["conversation_id"], row.get("query_id"), row.get("recommended_action"))
        if row["event_name"] == "ask_iris_action_started":
            started[key] = row
        elif row["event_name"] == "ask_iris_action_completed" and key in started:
            s = started.pop(key)
            start_ts = datetime.fromisoformat(s["event_timestamp"])
            end_ts = datetime.fromisoformat(row["event_timestamp"])
            latency_ms = max(int((end_ts - start_ts).total_seconds() * 1000), 0)
            events.append({
                "event_type": "[Agent] Tool Call",
                "user_id": row["user_id"],
                "time": to_epoch_ms(row["event_timestamp"]),
                "insert_id": f"agenttool_{row['event_id']}",
                "event_properties": {
                    "[Agent] Session ID": row["conversation_id"],
                    "[Agent] Agent ID": AGENT_ID,
                    "[Agent] Tool Name": row.get("recommended_action") or "unknown_action",
                    "[Agent] Invocation ID": f"{row['conversation_id']}_{row.get('query_id')}_{row.get('recommended_action')}",
                    "[Agent] Parent Message ID": row.get("query_id"),
                    "[Agent] Tool Success": True,
                    "[Agent] Latency Ms": latency_ms,
                },
            })
    return events


def build_session_end(row):
    props = {
        "[Agent] Session ID": row["conversation_id"],
        "[Agent] Agent ID": AGENT_ID,
        "[Agent] Output State": row["outcome"],
    }
    if row["outcome"] in ABANDON_OUTCOMES and row.get("turn_count"):
        props["[Agent] Abandonment Turn"] = int(row["turn_count"])
    return {
        "event_type": "[Agent] Session End",
        "user_id": row["user_id"],
        "time": to_epoch_ms(row["end_timestamp"]),
        "insert_id": f"agentend_{row['conversation_id']}",
        "event_properties": props,
    }


def send_batch(api_key, events, endpoint, dry_run):
    if dry_run:
        print(f"[dry-run] would POST {len(events)} events ({len(json.dumps(events)) / 1024:.1f} KB) to {endpoint}")
        return
    import requests
    body = json.dumps({"api_key": api_key, "events": events}).encode("utf-8")
    resp = requests.post(endpoint, data=body, headers={"Content-Type": "application/json"})
    print(resp.status_code, resp.text[:300])
    resp.raise_for_status()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--eu", action="store_true")
    parser.add_argument("--limit", type=int, default=None, help="Only process the first N rows per source file (testing)")
    args = parser.parse_args()

    api_key = os.environ.get("AMPLITUDE_API_KEY")
    if not api_key and not args.dry_run:
        print("AMPLITUDE_API_KEY is not set. Re-run with --dry-run, or export AMPLITUDE_API_KEY=...", file=sys.stderr)
        sys.exit(1)

    endpoint = EU_HTTP_API_ENDPOINT if args.eu else HTTP_API_ENDPOINT

    ask_iris_rows = load_csv("ask_iris_events.csv")
    conversations = load_csv("conversations.csv")
    if args.limit:
        ask_iris_rows = ask_iris_rows[:args.limit]
        conversations = conversations[:args.limit]

    events = []
    for row in ask_iris_rows:
        name = row["event_name"]
        if name in ("ask_iris_query_submitted", "ask_iris_follow_up_submitted"):
            events.append(build_user_message(row))
        elif name == "ask_iris_response_generated":
            events.append(build_ai_response(row))
        elif name == "ask_iris_response_rated":
            score = build_score(row)
            if score:
                events.append(score)
    events.extend(build_tool_calls(ask_iris_rows))
    for row in conversations:
        events.append(build_session_end(row))

    print(f"Built {len(events)} Agent Analytics events "
          f"(User Message / AI Response / Score / Tool Call / Session End).")
    for batch in chunked(events, MAX_EVENTS_PER_REQUEST):
        send_batch(api_key, batch, endpoint, args.dry_run)
        if not args.dry_run:
            time.sleep(SLEEP_BETWEEN_BATCHES_SEC)

    print("Done. In Amplitude: Agent Analytics -> Monitor / Sessions should now show data "
          "(allow a minute to index). Evaluators do not score retroactively — go to "
          "Agent Analytics -> Evaluators -> Runs and trigger a run against these sessions.")


if __name__ == "__main__":
    main()
