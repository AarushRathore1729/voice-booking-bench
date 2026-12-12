-- Each caller has an independent run and key. Count persisted state as well as HTTP responses.
WITH races AS (
    SELECT r.config->>'batch_id' AS batch, r.config->>'policy' AS policy,
           (r.config->>'round')::int AS trial,
           count(*) AS requests, count(DISTINCT l.idempotency_key) AS distinct_keys,
           count(*) FILTER (WHERE l.http_status=201) AS created,
           count(*) FILTER (WHERE l.http_status=409) AS conflicts,
           count(b.booking_id) AS saved,
           count(DISTINCT (l.request_payload->>'slot_iso')::timestamptz) AS requested_slots
    FROM runs r
    LEFT JOIN webhook_logs l USING(run_id)
    LEFT JOIN bookings b ON b.run_id=r.run_id
    WHERE r.pipeline_version='slot_race'
    GROUP BY 1,2,3
)
SELECT batch, policy, count(*) AS rounds, sum(requests) AS requests,
       sum(distinct_keys) AS distinct_keys, sum(created) AS created,
       sum(conflicts) AS conflicts, sum(saved) AS persisted,
       count(*) FILTER (WHERE saved>1) AS overbooked_slots,
       count(*) FILTER (WHERE requested_slots<>1 OR saved<>created OR requests<>created+conflicts) AS inconsistent_rounds
FROM races GROUP BY 1,2 ORDER BY 1,2;
