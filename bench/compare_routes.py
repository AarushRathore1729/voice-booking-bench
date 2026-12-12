"""Compare two extraction paths with identical speech input and real HTTP/TTS."""
from pathlib import Path
import json
from uuid import uuid4

from agent.run import run_case


def main():
    batch = str(uuid4())
    print(f"batch={batch}", flush=True)
    paths = sorted(Path("bench/challenge").glob("*.json"))
    if len(paths) != 12:
        raise ValueError("Expected the twelve published challenge manifests")
    for index, path in enumerate(paths):
        # Alternate order to distribute warm-up effects. Each pair shares one ASR pass.
        versions = ["always_model", "routed"]
        if index % 2:
            versions.reverse()
        first = run_case(path, versions[0], batch_id=batch)
        trace = json.loads((Path("artifacts") / first / "trace.json").read_text())
        run_case(path, versions[1], transcript_source=trace, batch_id=batch)


if __name__ == "__main__":
    main()
