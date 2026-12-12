"""Verify timeout-after-commit retries on the local booking service."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from psycopg.types.json import Jsonb

from booking_api.db import connect

CASE_ID = "retry-batch-fixture"
PHONE = "+919000000001"
SLOT = "2026-12-13T17:00:00+05:30"
REFERENCE = "2026-12-12T09:00:00+05:30"


def booking_count(run_id):
    with connect() as db:
        return db.execute(
            "SELECT count(*) FROM bookings WHERE run_id=%s AND case_id=%s", (run_id, CASE_ID)
        ).fetchone()["count"]


def trial(mode, api, batch_id):
    run_id = uuid4()
    with connect() as db:
        db.execute(
            "INSERT INTO runs(run_id,pipeline_version,is_synthetic,config) "
            "VALUES(%s,'retry_batch',true,%s)",
            (run_id, Jsonb({"source": "controlled-http", "mode": mode, "batch_id": str(batch_id)})),
        )
    payload = {"run_id": str(run_id), "case_id": CASE_ID, "phone_e164": PHONE, "slot_iso": SLOT}
    headers = {"X-Idempotency-Key": str(run_id)} if mode == "keyed" else {}
    with httpx.Client(base_url=api, trust_env=False, timeout=10) as client:
        try:
            client.post("/bookings", json=payload, headers={**headers, "X-Test-Delay": "2"}, timeout=0.75)
        except httpx.ReadTimeout:
            pass
        else:
            raise RuntimeError("Expected read timeout. Start the local API with ENABLE_TEST_FAULTS=1.")
        if booking_count(run_id) != 1:
            raise AssertionError(f"{run_id}: exactly one row must be visible before retry")
        response = client.post("/bookings", json=payload, headers={**headers, "X-Attempt": "2"})
    expected_status, expected_rows = (200, 1) if mode == "keyed" else (201, 2)
    row_count = booking_count(run_id)
    if response.status_code != expected_status or row_count != expected_rows:
        raise AssertionError(f"{run_id}: retry returned {response.status_code} and left {row_count} rows")
    return row_count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--per-mode", type=int, default=50)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.per_mode < 1 or not 1 <= args.workers <= 12:
        parser.error("use at least one operation per mode and between 1 and 12 workers")
    api = os.environ.get("BOOKING_API", "http://127.0.0.1:8000")
    if urlsplit(api).hostname not in ("localhost", "127.0.0.1", "::1"):
        parser.error("the reproduction expects a loopback API")
    with connect() as db:
        db.execute(
            """INSERT INTO test_cases(case_id,audio_path,lang,expected_action,expected_phone,expected_slot_iso,
               reference_time,audio_sha256,source)
               VALUES(%s,'fixture','en-IN','book',%s,%s,%s,'controlled-http','controlled-http')
               ON CONFLICT DO NOTHING""",
            (CASE_ID, PHONE, SLOT, REFERENCE),
        )
    batch_id = uuid4()
    print(f"batch_id={batch_id}", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for mode in ("unkeyed", "keyed"):
            futures = [pool.submit(trial, mode, api, batch_id) for _ in range(args.per_mode)]
            rows = [future.result() for future in futures]
            print(f"{mode}: {len(rows)} timeouts after verified commits, "
                  f"{sum(count - 1 for count in rows)} duplicate rows, {sum(rows)} total rows", flush=True)


if __name__ == "__main__":
    main()
