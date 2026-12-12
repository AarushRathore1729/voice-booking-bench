-- One row per attempt at a user task. An untouched reschedule fixture cannot count as success.
WITH outcomes AS (
 SELECT r.run_id,t.case_id,r.pipeline_version,r.is_synthetic,t.agent_claimed_booked,t.stage_error,c.expected_action,
        count(b.booking_id) AS row_count,
        count(b.booking_id) FILTER (WHERE b.last_action=c.expected_action
          AND b.phone_e164=c.expected_phone AND b.slot_iso=c.expected_slot_iso) AS matches
 FROM runs r JOIN run_traces t USING(run_id) JOIN test_cases c USING(case_id)
 LEFT JOIN bookings b ON (b.run_id,b.case_id)=(t.run_id,t.case_id)
 WHERE r.config->>'source' IN ('recorded','synthesized')
 GROUP BY r.run_id,t.case_id,r.pipeline_version,r.is_synthetic,t.agent_claimed_booked,t.stage_error,c.expected_action
)
SELECT *, CASE WHEN expected_action IN ('book','reschedule') THEN row_count=1 AND matches=1 END AS booking_correct,
        agent_claimed_booked AND NOT(row_count=1 AND matches=1) AS false_confirmation
FROM outcomes ORDER BY run_id,case_id;
