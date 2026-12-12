WITH outcomes AS (
    SELECT r.config->>'batch_id' AS batch_id, r.config->>'mode' AS mode, r.run_id,
           count(DISTINCT b.booking_id) AS persisted_rows,
           count(DISTINCT l.log_id) FILTER (WHERE l.attempt_no=2 AND l.http_status IN (200,201)) AS accepted_retries
    FROM runs r
    JOIN bookings b ON b.run_id=r.run_id
    JOIN webhook_logs l ON l.run_id=r.run_id AND l.case_id=b.case_id
    WHERE r.pipeline_version='retry_batch'
    GROUP BY 1,2,3
)
SELECT batch_id, mode, count(*) AS operations, sum(accepted_retries) AS accepted_retries,
       count(*) FILTER (WHERE persisted_rows>1) AS operations_with_duplicates,
       sum(persisted_rows) AS persisted_rows
FROM outcomes
GROUP BY 1,2
ORDER BY 1,2;
