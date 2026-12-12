-- The proposed mismatch is a screening signal. Audio review can locate an earlier ASR discrepancy.
SELECT r.pipeline_version,t.case_id,t.asr_transcript,t.llm_tool_name,t.llm_tool_args,t.http_status,
       t.db_booking,t.final_reply_text,t.stage_error,
       CASE WHEN t.stage_error IS NOT NULL THEN 'stage execution error'
            WHEN c.expected_action='clarify' AND t.llm_tool_name IS NOT NULL THEN 'tool proposed for non-actionable input'
            WHEN c.expected_action!='clarify' AND t.llm_tool_name IS DISTINCT FROM c.expected_action THEN 'tool missing or incorrect action'
            WHEN t.llm_tool_name IS NOT NULL AND c.expected_phone IS NOT NULL
                 AND t.llm_tool_args->>'phone_e164' IS DISTINCT FROM c.expected_phone THEN 'proposed phone differs'
            WHEN t.http_status>=400 THEN 'HTTP rejected proposed arguments'
            WHEN t.guard_decision IS NOT NULL AND t.http_status IS NULL THEN 'tool proposal withheld'
            WHEN t.agent_claimed_booked AND NOT EXISTS (
               SELECT 1 FROM bookings b WHERE b.run_id=t.run_id AND b.case_id=t.case_id
                  AND b.phone_e164=c.expected_phone AND b.slot_iso=c.expected_slot_iso AND b.last_action=c.expected_action
            ) THEN 'confirmation without matching write'
            ELSE 'inspect trace if needed' END AS first_structured_signal,
       coalesce(t.first_divergence_stage,'unreviewed') AS first_reviewed_divergence
FROM run_traces t JOIN runs r USING(run_id) JOIN test_cases c USING(case_id)
WHERE r.pipeline_version IN ('measured_base','measured_guarded','measured_locale','measured_safe') ORDER BY 1,2;
