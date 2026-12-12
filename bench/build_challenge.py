"""Synthesize the fixed follow-up English challenge in bench/challenge."""
import json
import os
from pathlib import Path

from agent.pipeline import speak

REFERENCE = "2026-12-12T09:00:00+05:30"
FIXTURE_PHONE = "+919000000099"
PRIOR_SLOT = "2026-12-12T15:00:00+05:30"


def main():
    if not os.getenv("PIPER_MODEL"):
        raise SystemExit("Set PIPER_MODEL to the local Lessac low ONNX file to generate WAVs")
    root = Path("bench/challenge")
    (root / "wav").mkdir(exist_ok=True)
    for item in json.loads((root.parent / "challenge_prompts.json").read_text()):
        case_id = "challenge-" + item["id"]
        manifest = {
            "case_id": case_id,
            "audio_path": f"wav/{case_id}.wav",
            "lang": "en",
            "source": "synthesized",
            "reference_time": REFERENCE,
            "expected_action": item["action"],
            "session_phone": FIXTURE_PHONE,
        }
        if item["action"] != "clarify":
            manifest.update(expected_phone=FIXTURE_PHONE, expected_slot_iso=item["slot"])
        if item.get("selected"):
            manifest.update(prior_phone=FIXTURE_PHONE, prior_slot=PRIOR_SLOT)
        speak(item["text"], root / manifest["audio_path"])
        (root / f"{case_id}.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
