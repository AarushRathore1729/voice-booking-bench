"""Check packaged audio, database exports, traces and case counts without any model downloads."""
import csv
import hashlib
import json
from pathlib import Path
import wave

def main():
    evidence=Path("evidence")
    rows=json.loads((evidence/"case_outcomes.json").read_text())
    versions={v:[] for v in ("measured_base","measured_guarded","measured_locale","measured_safe")}
    for r in rows:
        versions[r["version"]].append(r)
        case=json.loads((Path("bench/cases")/(r["case_id"]+".json")).read_text())
        assert case["expected_action"]==r["expected_action"]
        with wave.open(str(Path("bench/cases")/case["audio_path"])) as audio:
            assert audio.getnframes()>0
        traces=evidence/"runs"/r["version"]/r["case_id"]
        t=json.loads((traces/"trace.json").read_text())
        assert t["agent_claimed_booked"]==r["agent_claimed_booked"]
        assert t["asr_transcript"]==r["asr_transcript"] and not r["stage_error"]
        with wave.open(str(traces/"reply.wav")) as audio:
            assert audio.getnframes()>0
    for cases in versions.values():
        assert len({r["case_id"] for r in cases})==len(cases)==18
    for item in json.loads(Path("bench/public/manifest.json").read_text()):
        assert hashlib.sha256((Path("bench/public")/item["audio"]).read_bytes()).hexdigest()==item["sha256"]
    held=list(csv.DictReader((evidence/"07_holdout_outcomes.csv").open()))
    assert len(held)==6 and len({r["case_id"] for r in held})==6
    for r in held:
        assert not r["stage_error"]
        with wave.open(str(evidence/"runs"/"holdout_safe"/r["case_id"]/"reply.wav")) as audio:
            assert audio.getnframes()>0
    public_digests={i["sha256"] for i in json.loads(Path("bench/public/manifest.json").read_text())}
    for item in json.loads(Path("bench/public/holdout_sources.json").read_text()):
        digest=hashlib.sha256((Path("bench/public")/item["audio"]).read_bytes()).hexdigest()
        assert digest==item["sha256"] and digest not in public_digests
        public_digests.add(digest)
    assert len(public_digests)==16
    audit=list(csv.DictReader((evidence/"03_idempotency_audit.csv").open()))
    assert {r["mode"]:int(r["persisted_rows"]) for r in audit}=={"keyed":1,"unkeyed":2}
    print(f"Verified {len(rows)} scored run records, their reply WAVs, 6 additional held-out replies, 16 public audio digests and retry row counts.")

if __name__=="__main__": main()
