#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
api="${BOOKING_API:-http://127.0.0.1:8000}"
sql() {
    if [[ -n "${DATABASE_URL:-}" ]]; then
        psql "$DATABASE_URL" -X -qAt -v ON_ERROR_STOP=1 "$@"
    else
        docker compose exec -T db psql -X -qAt -v ON_ERROR_STOP=1 -U bench -d bench "$@"
    fi
}
run="$(sql -c 'SELECT gen_random_uuid()')"
case_id="timeout-demo"
sql <<SQL
INSERT INTO test_cases(case_id,audio_path,lang,expected_action,expected_phone,expected_slot_iso,reference_time,audio_sha256,prior_slot) VALUES ('$case_id','fixture','en-IN','book','+919000000001',
 '2026-12-13T17:00:00+05:30','2026-12-12T09:00:00+05:30','controlled-http',NULL)
 ON CONFLICT DO NOTHING;
INSERT INTO runs(run_id,pipeline_version,is_synthetic,config)
 VALUES('$run','timeout_repro',true,'{"source":"controlled-http"}');
SQL
payload="{\"run_id\":\"$run\",\"case_id\":\"$case_id\",\"phone_e164\":\"+919000000001\",\"slot_iso\":\"2026-12-13T17:00:00+05:30\"}"
count_rows() { sql -c "SELECT count(*) FROM bookings WHERE run_id='$run'"; }
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
for mode in unkeyed keyed; do
    key=()
    if [[ "$mode" == keyed ]]; then key=(-H "X-Idempotency-Key: $run:1:1"); fi
    before="$(count_rows)"
    rc=0
    curl -sS --max-time 0.5 -o "$tmp/first" -H 'Content-Type: application/json' "${key[@]}" \
      -H 'X-Test-Delay: 2' --data "$payload" "$api/bookings" || rc=$?
    [[ "$rc" == 28 ]] || { echo "Expected curl timeout 28; got $rc. Start API with ENABLE_TEST_FAULTS=1."; exit 1; }
    # Only continue once a separate PostgreSQL connection observes the committed row.
    [[ "$(count_rows)" == "$((before+1))" ]] || { echo "No committed write observed"; exit 1; }
    status="$(curl -sS -o "$tmp/reply" -w '%{http_code}' -H 'Content-Type: application/json' "${key[@]}" \
      -H 'X-Attempt: 2' --data "$payload" "$api/bookings")"
    expected=2
    if [[ "$mode" == keyed ]]; then expected=1; [[ "$status" == 200 ]]; else [[ "$status" == 201 ]]; fi
    after="$(count_rows)"
    [[ "$((after-before))" == "$expected" ]]
    echo "$mode: first response timed out; retry HTTP $status; persisted $expected booking row(s)"
done
echo "run_id=$run"
