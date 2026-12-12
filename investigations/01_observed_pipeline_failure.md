# Correct words, rejected booking

**Observed input.** Read the trace for the synthesized case synth-1. The reference clock is Saturday, 12 December 2026 at 09:00 in Asia/Kolkata, and the application supplies a dummy callback number. The request is for tomorrow at 5 pm.

**Baseline.** Whisper transcribed the request accurately. The model chose the book tool and copied the supplied phone, but emitted a slot beginning with Europe/Calcutta/ followed by an ISO-like date. It also used 12 December rather than 13 December. The booking API correctly returned 422. The agent declined to confirm, and PostgreSQL contained no booking for the case.

**Where the error began.** The transcript preserves both tomorrow and 5 pm. The raw tool arguments already contain the bad timestamp before the HTTP request. That rules out the HTTP transport and the database as sources of the wrong date. The first measured divergence is at tool argument extraction.

**Change.** Before the write, check that the phone comes from the caller context or a complete number in the transcript. Where both a relative day and an explicit AM/PM time can be resolved, build the timestamp from the reference clock in Asia/Kolkata. Otherwise a malformed timestamp triggers a non-confirmation. A separate rule rejects explicit unavailability. This is a narrow deterministic check; an ambiguous or mistranscribed time can still produce a failure.

**Verification.** Compare the baseline and guarded rows for synth-1 in evidence/04_case_outcomes.csv. Compare stored action, phone and slot with the manifest in bench/cases/synth-1.json. Each run has its own MP3 or WAV reply and trace. The source script was synthesized, so this is a measured model error on synthesized input, not a human call.

**Observed public-audio limitation.** For the English recording slurp-2 the annotation asks to schedule a meeting tomorrow at 10 am. Whisper tiny preserved the time but changed the meeting request into unrelated words. The model produced no booking tool call. Changing the post-extraction validator alone cannot restore an intent that never reached it. This motivated the separately reported larger-ASR and known-language run.
