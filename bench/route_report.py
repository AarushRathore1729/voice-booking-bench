"""Generate a portable, self-contained audio comparison for a measured batch."""
import base64
import csv
from html import escape
import json
from pathlib import Path

ROOT = Path("evidence")
LABEL = {"always_model": "Always call Qwen", "routed": "Route by intent"}


def player(path):
    audio = base64.b64encode(path.read_bytes()).decode()
    return f'<audio controls preload="none" src="data:audio/wav;base64,{audio}"></audio>'


def decision(row):
    source = ROOT / "routes" / row["batch"] / row["policy"] / row["case_id"]
    trace = json.loads((source / "trace.json").read_text())
    correct = row["correct"] == "True"
    status = "Matched" if correct else "Missed"
    route = "Direct" if row["route"] == "direct" else "Qwen"
    evidence = {
        "proposal": trace["config"].get("direct_tool") or trace.get("llm_tool_args"),
        "decision": trace.get("guard_decision"),
        "http": trace.get("http_status"),
        "booking": trace.get("db_booking"),
    }
    return f"""<div class="decision">
      <span class="{'pass' if correct else 'miss'}">{status}</span>
      <h3>{LABEL[row['policy']]}</h3>
      <small>{route} · intent stage {float(row['intent_ms']):,.2f} ms</small>
      <p>{escape(row['final_reply_text'])}</p>
      {player(source / 'reply.wav')}
      <details><summary>Inspect booking trace</summary>
      <pre>{escape(json.dumps(evidence, indent=2, ensure_ascii=False))}</pre></details></div>"""


def main():
    batches = json.loads((ROOT / "route_summary.json").read_text())
    if len(batches) != 1:
        raise ValueError("Render one paired batch from a clean evaluation database")
    batch, scores = next(iter(batches.items()))
    with (ROOT / "11_route_trials.csv").open() as file:
        rows = list(csv.DictReader(file))
    with (ROOT / "10_calendar_races.csv").open() as file:
        race = {row["policy"]: row for row in csv.DictReader(file)}
    prior, current = scores["always_model"], scores["routed"]
    summary = [
        ("Exact bookings", "exact", " / 7"), ("Safe abstentions", "safe_abstentions", " / 5"),
        ("LLM calls", "model_calls", " / 12"), ("False confirmations", "false_confirmations", ""),
        ("Total intent time", "total_intent_ms", " ms"),
    ]
    table = "".join(f"<tr><th>{title}</th><td>{prior[key]:,}{unit}</td>"
                    f"<td>{current[key]:,}{unit}</td></tr>" for title, key, unit in summary)
    cases = []
    options = []
    for case_id in sorted({r["case_id"] for r in rows if r["batch"] == batch}):
        pair = [r for r in rows if r["batch"] == batch and r["case_id"] == case_id]
        row = pair[0]
        label = row["expected_action"].capitalize()
        timing = row["expected_slot_iso"] or "No booking requested or insufficient information"
        options.append(f'<option value="{case_id}">{case_id[-2:]} · {label}</option>')
        body = "".join(decision(value) for value in pair)
        cases.append(f"""<article id="{case_id}" {'hidden' if cases else ''}>
        <small>Whisper transcript</small><h2>{escape(row['asr_transcript'])}</h2>
        {player(Path('bench/challenge/wav') / (case_id + '.wav'))}
        <p><b>Expected</b> · {label} · {escape(timing)}</p>
        <div class="grid">{body}</div></article>""")
    template = Path("bench/route_report.html").read_text()
    result = (template.replace("{{TABLE}}", table).replace("{{OPTIONS}}", "".join(options))
              .replace("{{CASES}}", "".join(cases))
              .replace("{{LEGACY}}", escape(race["legacy"]["overbooked_slots"]))
              .replace("{{EXCLUSIVE}}", escape(race["exclusive"]["overbooked_slots"]))
              .replace("{{ROUNDS}}", escape(race["exclusive"]["rounds"])))
    (ROOT / "comparison.html").write_text(result)


if __name__ == "__main__":
    main()
