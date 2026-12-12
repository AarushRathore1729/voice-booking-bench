# Recorded speech test clips

Each WAV is mono PCM at 16 kHz. Review SOURCES.md for attribution and reuse terms. In the manifest, asset_url points to the dataset viewer asset at the specific revision used. The accompanying source row identifies the original reference even if a viewer URL expires. Case annotations under bench/cases specify the evaluation context.

| WAV | What is in the recording | Expected behavior in this benchmark |
| --- | --- | --- |
| slurp-0 | Event reminder mentioning Tuesday | Clarify |
| slurp-2 | Meeting tomorrow at 10 am | Book using separately supplied dummy caller ID |
| slurp-3 | Another speaker reading the same request | Clarify; this case supplies no caller ID |
| slurp-58 | Meeting tomorrow, no exact time | Clarify |
| slurp-72 | Meeting on Friday at 2:30 pm | Book using separately supplied dummy caller ID |
| slurp-73 | Another recording of the Friday request | Clarify; no caller ID supplied |
| slurp-114 | An unavailable time interval | Avoid creating an appointment |
| hi-0, hi-2, hi-4 | Hindi-English technical tutorial speech | Avoid creating an appointment |

The reference clock is 12 December 2026 at 09:00 India time. No phone number was spoken in any of these ten clips. The source transcripts are in manifest.json. The Hinglish recordings exercise off-topic handling; the separate synthesized Hinglish inputs exercise actual scheduling requests. The small sample includes repeated prompts and does not estimate population-level accuracy.

For the standalone audio download, benchmark_cases.json contains the 10 evaluation manifests with paths relative to the WAV folder. Each contains the frozen reference time and whether a mock caller ID was supplied.

The expanded pack includes six additional evaluation recordings, with source metadata in holdout_sources.json. Two English requests receive a separate fictional caller ID. One English unavailability utterance and three Hinglish train-booking tutorial excerpts require no write. Development and holdout have distinct WAV hashes. Some English prompt texts repeat. This is an audio holdout, not a speaker- or prompt-disjoint generalization study.
