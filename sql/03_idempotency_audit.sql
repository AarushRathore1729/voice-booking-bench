SELECT r.run_id,CASE WHEN b.idempotency_key IS NULL THEN 'unkeyed' ELSE 'keyed' END AS mode,
       count(*) AS persisted_rows
FROM bookings b JOIN runs r USING(run_id) WHERE r.pipeline_version='timeout_repro'
GROUP BY r.run_id,mode ORDER BY 1,2;
