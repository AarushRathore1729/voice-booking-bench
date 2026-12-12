"""Export per-pair evidence and fail on missing or unmatched observations."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import shutil
from statistics import median
import wave

from booking_api.db import connect

OUT = Path("evidence")
TRIALS = OUT / "11_route_trials.csv"
RACES = OUT / "10_calendar_races.csv"


def export():
    with connect() as db:
        for path in (RACES, TRIALS):
            result = db.execute((Path("sql") / (path.stem + ".sql")).read_text())
            with path.open("w", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=[col.name for col in result.description], lineterminator="\n")
                writer.writeheader()
                writer.writerows(result.fetchall())


def verify_row(row, publish):
    name = row["case_id"]
    case = json.loads((Path("bench/challenge") / (name + ".json")).read_text())
    clip = Path("bench/challenge") / case["audio_path"]
    assert sha256(clip.read_bytes()).hexdigest() == row["audio_sha256"]
    assert case["expected_action"] == row["expected_action"]
    assert not row["stage_error"] and row["correct"] in ("True", "False")
    assert row["route"] in ("direct", "model")
    assert bool(row["llm_ms"]) == (row["route"] == "model")
    target = OUT / "routes" / row["batch"] / row["policy"] / name
    if publish:
        target.mkdir(parents=True, exist_ok=True)
        for file in ("trace.json", "reply.wav"):
            shutil.copy2(Path("artifacts") / row["run_id"] / file, target / file)
    trace = json.loads((target / "trace.json").read_text())
    assert trace["asr_transcript"] == row["asr_transcript"]
    assert trace["final_reply_text"] == row["final_reply_text"]
    with wave.open(str(target / "reply.wav")) as audio:
        assert audio.getnframes() > 0


def summarize(rows):
    return dict(
        trials=len(rows),
        actionable=sum(r["expected_action"] != "clarify" for r in rows),
        exact=sum(r["correct"] == "True" and r["expected_action"] != "clarify" for r in rows),
        safe_abstentions=sum(r["correct"] == "True" and r["expected_action"] == "clarify" for r in rows),
        model_calls=sum(r["route"] == "model" for r in rows),
        confirmations=sum(r["agent_claimed_booked"] == "True" for r in rows),
        false_confirmations=sum(r["false_confirmation"] == "True" for r in rows),
        median_intent_ms=round(median(float(r["intent_ms"]) for r in rows), 2),
        total_intent_ms=round(sum(float(r["intent_ms"]) for r in rows), 2),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if not args.verify:
        export()
    with TRIALS.open() as file:
        trials = list(csv.DictReader(file))
    assert trials
    summaries = {}
    for batch in sorted({row["batch"] for row in trials}):
        rows = [r for r in trials if r["batch"] == batch]
        assert len(rows) == 24 and len({r["case_id"] for r in rows}) == 12
        for row in rows:
            verify_row(row, not args.verify)
        for case in {r["case_id"] for r in rows}:
            pair = [r for r in rows if r["case_id"] == case]
            assert len(pair) == 2 and {r["policy"] for r in pair} == {"routed", "always_model"}
            assert pair[0]["asr_transcript"] == pair[1]["asr_transcript"]
            assert sum(bool(r["asr_ms"]) for r in pair) == 1
        summaries[batch] = {policy: summarize([r for r in rows if r["policy"] == policy])
                            for policy in ("always_model", "routed")}
    with RACES.open() as file:
        races = list(csv.DictReader(file))
    assert races, "Missing calendar race data"
    for batch in {r["batch"] for r in races}:
        pair = [r for r in races if r["batch"] == batch]
        assert len(pair) == 2 and {r["policy"] for r in pair} == {"legacy", "exclusive"}
        assert pair[0]["requests"] == pair[1]["requests"] and pair[0]["rounds"] == pair[1]["rounds"]
        for row in pair:
            assert row["inconsistent_rounds"] == "0" and row["distinct_keys"] == row["requests"]
            expected = row["rounds"] if row["policy"] == "exclusive" else row["requests"]
            assert row["created"] == row["persisted"] == expected
    summary = json.dumps(summaries, indent=2) + "\n"
    result = OUT / "route_summary.json"
    if args.verify:
        assert result.read_text() == summary
    else:
        result.write_text(summary)
    print(summary)
    print(races)


if __name__ == "__main__":
    main()
