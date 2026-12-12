"""Package paired follow-up results and verify the audio/SQL denominator."""
import csv
import json
from collections import Counter
from pathlib import Path
import shutil
import wave

EVIDENCE = Path("evidence")
ROWS = EVIDENCE / "08_spoken_slot_comparison.csv"
GROUPS = {
    "development": ("measured_safe", 18, 9),
    "additional_recordings": ("holdout_safe", 6, 2),
}


def summarize(rows, cohort, version):
    selected = [r for r in rows if r["cohort"] == cohort and r["version"] == version]
    counts = Counter(tested=len(selected))
    for row in selected:
        assert not row["stage_error"], row
        assert row["agent_claimed_booked"] in ("True", "False"), row
        correct = row["task_correct"] == "True"
        if row["expected_action"] == "clarify":
            counts.update(should_abstain=1, safe_abstentions=int(correct))
        else:
            counts.update(actionable=1, exact_bookings=int(correct))
        counts.update(
            confirmations=int(row["agent_claimed_booked"] == "True"),
            false_confirmations=int(row["false_confirmation"] == "True"),
        )
    return {row["case_id"] for row in selected}, counts


def copy_trace(row, cohort, commit_results):
    case_dir = "cases" if cohort == "development" else "holdout"
    manifest = Path("bench") / case_dir / (row["case_id"] + ".json")
    fixture = json.loads(manifest.read_text())
    assert fixture["expected_action"] == row["expected_action"]
    with wave.open(str(manifest.parent / fixture["audio_path"])) as input_wav:
        assert input_wav.getnframes() > 0
    if row["version"] not in ("spoken_slots", "spoken_slot_replay"):
        return
    dest = EVIDENCE / "spoken_slots" / cohort / row["version"] / row["case_id"]
    if commit_results:
        dest.mkdir(parents=True, exist_ok=True)
        source = Path("artifacts") / row["run_id"]
        for filename in ("trace.json", "reply.wav"):
            shutil.copy2(source / filename, dest / filename)
    trace = json.loads((dest / "trace.json").read_text())
    assert trace["asr_transcript"] == row["asr_transcript"] and trace["final_reply_text"] == row["final_reply_text"]
    with wave.open(str(dest / "reply.wav")) as reply_wav:
        assert reply_wav.getnframes() > 0


def main(commit_results=True):
    with ROWS.open() as source:
        rows = list(csv.DictReader(source))
    all_counts = {}
    for cohort, (control, expected_total, expected_actionable) in GROUPS.items():
        baseline, baseline_counts = summarize(rows, cohort, control)
        current, current_counts = summarize(rows, cohort, "spoken_slot_replay")
        assert baseline == current and len(current) == expected_total
        for counts in (baseline_counts, current_counts):
            assert counts["tested"] == expected_total and counts["actionable"] == expected_actionable
        all_counts[cohort] = {"prior": dict(baseline_counts), "candidate": dict(current_counts)}
    smoke_cases, smoke_counts = summarize(rows, "development", "spoken_slots")
    assert smoke_cases == {"synth-2", "slurp-72", "synth-5"}
    assert smoke_counts["tested"] == 3
    all_counts["fresh_audio_smoke"] = dict(smoke_counts)
    for row in rows:
        copy_trace(row, row["cohort"], commit_results)
    rendered = json.dumps(all_counts, indent=2, sort_keys=True) + "\n"
    out = EVIDENCE / "spoken_slot_summary.json"
    if commit_results:
        out.write_text(rendered)
    else:
        assert out.read_text() == rendered
    print(rendered, end="")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Validate the packaged SQL, trace and audio evidence")
    main(commit_results=not parser.parse_args().verify)
