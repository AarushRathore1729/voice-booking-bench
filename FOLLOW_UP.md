# Grounding appointment times in speech

The previous booking policy mixed the model's timestamp with partial checks from the transcript. It dropped a request for Friday at half past two because the model emitted an invalid timestamp. It also dropped an independently synthesized Monday request at “10.30 a.m.”. The revised policy resolves both the day and time from the transcript and uses the language model's tool selection as the intent signal. An explicit move request can select the existing appointment. When the transcript offers too little evidence, the agent asks for clarification. The clinic's 09:00–18:00 hours disambiguate a spoken half-hour without AM or PM.

## Paired evaluation

The replay uses the same ASR transcripts and original model tool proposals for both policies. It executes the revised booking policy, real HTTP calls, PostgreSQL writes and Piper replies. The fresh smoke runs rerun every stage from the WAV. The follow-up archive retains the original 78 audio trials and reports the new experiments separately.

| Cohort | Exact bookings, prior → revised | Safe abstentions, prior → revised | False confirmations, revised |
| --- | ---: | ---: | ---: |
| 18 development inputs | 5/9 → 6/9 | 9/9 → 9/9 | 0 of 6 |
| 6 additional public recordings | 0/2 → 0/2 | 4/4 → 4/4 | 0 issued |
| 3 targeted fresh WAV runs | 2/2 for revised | 1/1 for revised | 0 of 2 |

The timing rules recovered two requests in the paired replay and refused one previously accepted after Whisper garbled the booking verb. The same two recoveries passed fresh audio runs. The additional public recordings still expose failures in recognizing appointment intent. They were evaluated in the original report, so this round uses them as a regression set. They supply no human-recorded Hinglish appointment requests.

See [per-case SQL output](evidence/08_spoken_slot_comparison.csv), [machine-readable summary](evidence/spoken_slot_summary.json), and [trace and reply files](evidence/spoken_slots/). Replay stages intentionally have blank ASR and LLM latency fields because those outputs were reused.

## Timeout after commit

The local FastAPI service committed each request before withholding its response. The test observed a real client-side read timeout and used a separate PostgreSQL connection to verify the first write before making each retry. It ran 50 keyed and 50 unkeyed operations with eight workers.

| Retry policy | Verified timeouts and successful retries | Operations with duplicate bookings | Persisted rows |
| --- | ---: | ---: | ---: |
| No idempotency key | 50 | 50 | 100 |
| Stable idempotency key | 50 | 0 | 50 |

Run `python -m repro.retry_batch --per-mode 50 --workers 8` with the loopback API started using `ENABLE_TEST_FAULTS=1`. [SQL audit](sql/09_retry_batch.sql) · [exported results](evidence/09_retry_batch.csv) · [reproduction log](evidence/retry-batch.txt)
