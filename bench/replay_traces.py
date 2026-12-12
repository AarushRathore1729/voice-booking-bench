"""Change only booking policy by reusing the bundled ASR and tool traces."""
import json
from pathlib import Path

from agent.run import run_case
from bench.verify_evidence import main as verify_original_evidence


def main():
    verify_original_evidence()
    pairs = (("cases", "measured_safe"), ("holdout", "holdout_safe"))
    for directory, prior in pairs:
        for fixture in sorted((Path("bench") / directory).glob("*.json")):
            upstream = Path("evidence/runs") / prior / fixture.stem / "trace.json"
            trace = json.loads(upstream.read_text())
            run_case(fixture, "spoken_slot_replay", upstream_trace=trace)


if __name__ == "__main__":
    main()
