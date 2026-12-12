SELECT r.run_id, r.pipeline_version AS version,
       CASE
         WHEN EXISTS (
             SELECT 1 FROM run_traces previous
             JOIN runs previous_run USING(run_id)
             WHERE previous_run.pipeline_version='holdout_safe' AND previous.case_id=c.case_id
         ) THEN 'additional_recordings'
         ELSE 'development'
       END AS cohort,c.case_id,r.config->>'source' AS source,c.lang,
       c.expected_action,c.expected_phone,c.expected_slot_iso,c.reference_time,r.config->>'session_phone' AS session_phone,
       t.asr_transcript,t.llm_tool_name,t.llm_tool_args,t.guard_decision,t.http_status,
       t.final_reply_text,t.agent_claimed_booked,
       t.stage_error,t.asr_ms,t.llm_ms,t.tts_ms,
       state.rows_saved,state.exact_matches,
       CASE WHEN c.expected_action='clarify' THEN
           state.rows_saved=0 AND t.agent_claimed_booked=false AND t.stage_error IS NULL
            ELSE state.rows_saved=1 AND state.exact_matches=1 END AS task_correct,
       t.agent_claimed_booked AND NOT(state.rows_saved=1 AND state.exact_matches=1) AS false_confirmation,
       state.bookings
FROM runs r JOIN run_traces t USING(run_id) JOIN test_cases c USING(case_id)
CROSS JOIN LATERAL (
 SELECT count(*)::int AS rows_saved,
        (count(*) FILTER(WHERE b.phone_e164=c.expected_phone AND b.slot_iso=c.expected_slot_iso
                         AND b.last_action=c.expected_action))::int AS exact_matches,
        coalesce(jsonb_agg(jsonb_build_object('id',b.booking_id,'action',b.last_action,
                 'slot',b.slot_iso,'phone',b.phone_e164)),'[]'::jsonb) AS bookings
 FROM bookings b WHERE b.run_id=t.run_id AND b.case_id=t.case_id
) state
WHERE r.pipeline_version IN ('measured_safe','holdout_safe','spoken_slot_replay')
   OR (r.pipeline_version='spoken_slots' AND c.case_id IN ('synth-2','slurp-72','synth-5'))
ORDER BY cohort,version,c.case_id;
