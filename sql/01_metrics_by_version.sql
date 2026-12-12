WITH cases AS (
 SELECT r.pipeline_version,r.config->>'source' AS source,c.expected_action,
        t.agent_claimed_booked,t.stage_error,t.run_id,c.case_id,
        count(b.booking_id) AS row_count,
        count(b.booking_id) FILTER (WHERE b.phone_e164=c.expected_phone AND b.slot_iso=c.expected_slot_iso
          AND b.last_action=c.expected_action) AS matches
 FROM run_traces t JOIN runs r USING(run_id) JOIN test_cases c USING(case_id)
 LEFT JOIN bookings b ON (b.run_id,b.case_id)=(t.run_id,t.case_id)
 WHERE r.pipeline_version IN ('measured_base','measured_guarded','measured_locale','measured_safe')
 GROUP BY r.pipeline_version,r.config->>'source',c.expected_action,t.agent_claimed_booked,
          t.stage_error,t.run_id,c.case_id
)
SELECT pipeline_version,source,count(*) AS tested,
 count(*) FILTER(WHERE expected_action!='clarify') AS actionable,
 count(*) FILTER(WHERE expected_action!='clarify' AND row_count=1 AND matches=1) AS correct_bookings,
 count(*) FILTER(WHERE expected_action='clarify') AS should_abstain,
 count(*) FILTER(WHERE expected_action='clarify' AND row_count=0 AND agent_claimed_booked=false AND stage_error IS NULL) AS safe_abstentions,
 count(*) FILTER(WHERE agent_claimed_booked) AS confirmations,
 count(*) FILTER(WHERE agent_claimed_booked AND NOT (row_count=1 AND matches=1)) AS false_confirmations,
 count(*) FILTER(WHERE stage_error IS NOT NULL OR agent_claimed_booked IS NULL) AS incomplete
FROM cases GROUP BY pipeline_version,source ORDER BY 1,2;
