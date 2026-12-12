# Investigating a booking mismatch

| Symptom | First check | Evidence that separates causes |
| --- | --- | --- |
| No booking | Compare the original WAV, reference transcript and run transcript | A lost action or time points to ASR; a correct transcript with no tool proposal points further downstream |
| 422 booking response | Open the client attempt, including JSON sent and validation response | An invalid phone or timestamp exists before the database write |
| Wrong booking after a positive reply | Join the run to the saved row and compare action, phone and timestamp | A successful HTTP status records acceptance, not correctness relative to the caller |
| Correct booking but no audible confirmation | Check stage_error, reply_audio and final_reply_text | A TTS failure can happen after the booking commits |
| Client timeout | Check the row from another connection, compare retry keys and response receipts | A timeout after commit needs an idempotent retry; the client does not know whether the write happened |
| Suspiciously low false-confirmation rate | Inspect correct_bookings/actionable alongside confirmations and incomplete cases | A system that never confirms can have zero false confirmations and no successful bookings |
