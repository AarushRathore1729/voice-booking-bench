"""Race independent callers for a single appointment over loopback HTTP."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import os
from threading import Barrier
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from psycopg.types.json import Jsonb
from booking_api.db import connect

CASE = "slot-race"
START = datetime.fromisoformat("2027-02-01T09:00:00+05:30")


def contenders(db, batch, calendar, round_number, count):
    slot = (START + timedelta(minutes=30 * round_number)).isoformat()
    payloads = []
    for index in range(count):
        run = uuid4()
        config = {
            "batch_id": str(batch), "round": round_number, "source": "controlled-http",
            "policy": "exclusive" if calendar else "legacy",
        }
        if calendar:
            config["calendar_id"] = str(calendar)
        db.execute(
            "INSERT INTO runs(run_id,pipeline_version,is_synthetic,config) VALUES(%s,'slot_race',true,%s)",
            (run, Jsonb(config)),
        )
        payloads.append({
            "run_id": str(run), "case_id": CASE, "slot_iso": slot,
            "phone_e164": f"+91900000{index:04d}",
        })
    return payloads


def claim(client, payload, gate):
    gate.wait(timeout=20)
    response = client.post("/bookings", json=payload, headers={"X-Idempotency-Key": payload["run_id"]})
    if response.status_code == 409 and response.json().get("detail") != "slot already occupied":
        raise AssertionError(response.text)
    return response.status_code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=100)
    parser.add_argument("--callers", type=int, default=8)
    options = parser.parse_args()
    if not 2 <= options.callers <= 16 or options.rounds < 1:
        parser.error("Use 2 to 16 callers and at least one round")
    api = os.getenv("BOOKING_API", "http://127.0.0.1:8000")
    if urlsplit(api).hostname not in {"127.0.0.1", "::1", "localhost"}:
        parser.error("Use a loopback API for local races")
    batch = uuid4()
    calendar = uuid4()
    print(f"batch={batch}", flush=True)
    with connect() as db:
        db.execute(
            """INSERT INTO test_cases(case_id,audio_path,lang,expected_action,reference_time,audio_sha256)
               VALUES(%s,'fixture','en','book',%s,'controlled-http') ON CONFLICT DO NOTHING""",
            (CASE, START),
        )
    with ThreadPoolExecutor(max_workers=options.callers) as pool, httpx.Client(
        base_url=api, trust_env=False, timeout=20
    ) as client:
        for round_number in range(options.rounds):
            for resource in (None, calendar):
                with connect() as db:
                    payloads = contenders(db, batch, resource, round_number, options.callers)
                gate = Barrier(options.callers)
                jobs = [pool.submit(claim, client, item, gate) for item in payloads]
                statuses = sorted(job.result() for job in jobs)
                expected = [201] + [409] * (options.callers - 1) if resource else [201] * options.callers
                if statuses != expected:
                    raise AssertionError(f"Round {round_number}: {statuses}")
    print(f"{options.rounds} rounds per policy with {options.callers} callers per round", flush=True)


if __name__ == "__main__":
    main()
