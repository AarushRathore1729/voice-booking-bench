# One real write, one wrong promise

The guarded run of synth-hi-2 demonstrates the limit of reading a booking back after commit. The synthesized request asks to move an existing appointment to Monday at 10 am. The prior booking is part of the case fixture. The tiny ASR rendered the reschedule wording and time phonetically. The next stage proposed the book tool rather than reschedule, with 09:00 in its arguments.

The validated path corrected the date to Monday but permitted a new booking. The reply announced a booking at 09:00. PostgreSQL contained the old appointment and the new one. HTTP succeeded and read-back succeeded. Comparison against the annotated action, exact appointment time and row count identified a false confirmation.

The reference script and audio are in bench/synthetic/. Direct evidence is in evidence/runs/measured_guarded/synth-hi-2/ and the matching row of evidence/04_case_outcomes.csv. The raw proposed slot is in the trace; the post-validation payload is in the HTTP attempts. A query that scores only HTTP 2xx or the presence of any booking ID would miss this case.

The subsequent measured_safe run tests one change: if a booking is already selected and the model proposes creating a new booking, require an explicit request for an additional appointment or ask the caller to clarify. This uses session state and the transcript. It does not consult the expected action. Compare the matched synth-hi-2 cases in measured_locale and measured_safe in the case export. Preventing a second booking does not itself complete the requested reschedule; the booking-correctness metric still counts a missed reschedule as a failure.
