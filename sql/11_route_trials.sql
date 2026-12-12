SELECT r.config->>'batch_id' AS batch, r.pipeline_version AS policy, r.run_id,
       c.case_id, c.audio_sha256, c.expected_action, c.expected_slot_iso, c.expected_phone,
       t.asr_transcript, r.config->>'route' AS route,
       round((r.config->>'intent_ms')::numeric, 2) AS intent_ms,
       t.asr_ms, t.llm_ms, t.tts_ms, t.http_status, t.stage_error,
       t.guard_decision, t.agent_claimed_booked, t.final_reply_text,
       state.saved, state.matches,
       CASE WHEN c.expected_action='clarify'
            THEN state.saved=0 AND NOT t.agent_claimed_booked AND t.stage_error IS NULL
            ELSE state.saved=1 AND state.matches=1 AND t.agent_claimed_booked AND t.stage_error IS NULL
       END AS correct,
       t.agent_claimed_booked AND NOT (state.saved=1 AND state.matches=1) AS false_confirmation
FROM runs r JOIN run_traces t USING(run_id) JOIN test_cases c USING(case_id)
CROSS JOIN LATERAL (
    SELECT count(*) AS saved,
           count(*) FILTER (WHERE b.last_action=c.expected_action AND b.phone_e164=c.expected_phone
                            AND b.slot_iso=c.expected_slot_iso) AS matches
    FROM bookings b WHERE b.run_id=r.run_id AND b.case_id=t.case_id
) state
WHERE r.pipeline_version IN ('always_model','routed') AND r.config ? 'batch_id'
ORDER BY batch, c.case_id, policy;
