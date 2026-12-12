SELECT r.pipeline_version, count(*) AS clips,
  round((percentile_cont(.5) WITHIN GROUP (ORDER BY t.asr_ms))::numeric,1) AS asr_p50_ms,
  round((percentile_cont(.95) WITHIN GROUP (ORDER BY t.asr_ms))::numeric,1) AS asr_p95_ms,
  round((percentile_cont(.5) WITHIN GROUP (ORDER BY t.llm_ms))::numeric,1) AS llm_p50_ms,
  round((percentile_cont(.95) WITHIN GROUP (ORDER BY t.llm_ms))::numeric,1) AS llm_p95_ms,
  round((percentile_cont(.5) WITHIN GROUP (ORDER BY t.tts_ms))::numeric,1) AS tts_p50_ms,
  round((percentile_cont(.95) WITHIN GROUP (ORDER BY t.tts_ms))::numeric,1) AS tts_p95_ms
FROM run_traces t JOIN runs r USING(run_id)
WHERE r.pipeline_version IN ('measured_base','measured_guarded','measured_locale','measured_safe')
GROUP BY r.pipeline_version ORDER BY 1;
