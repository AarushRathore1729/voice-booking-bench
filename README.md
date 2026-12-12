# Voice Booking Bench

A caller says “Wednesday at ten thirty in the morning.” Did the agent save the right slot? What if another caller took it first? This project checks both questions against committed PostgreSQL rows and the agent's spoken reply.

**Open [the audio comparison](evidence/comparison.html)** after downloading the repository. Choose any of 12 requests to hear the original clip and both replies, then expand the traces to inspect tool arguments, HTTP status and saved state. The report works offline.

## Measured results

| Experiment | Control | Change | Evidence |
| --- | --- | --- | --- |
| Qwen calls on 12 synthesized English requests | 12 | 8 with intent routing | [Paired traces](evidence/11_route_trials.csv) |
| Exact bookings on the seven actionable requests | 4/7 | 6/7 with routing and time normalization | [SQL grading](sql/11_route_trials.sql) |
| Total intent time on this CPU run | 55.75 s | 35.45 s across the same 12 transcripts | [Timing summary](evidence/route_summary.json) |
| Overbooked slots across 100 eight-way races per policy | 100/100 | 0/100 with shared calendar enforcement | [Concurrency audit](evidence/10_calendar_races.csv) |
| Duplicate bookings after a timeout and retry | 50/50 | 0/50 with a stable operation key | [Retry audit](evidence/09_retry_batch.csv) |

The paired experiment used one Whisper pass per clip. Both versions received the same transcript, ran their own decision logic and synthesized their own reply. The routed agent handled four explicit requests directly and used Qwen for eight. Both versions abstained on all five ambiguous, negated or informational cases. The revised agent issued six correct confirmations and missed one booking. Intent time covers routing and model calls only. These are small, synthetic development measurements.

The [original 78 audio trials](RESULTS.md) used 16 public recordings and eight synthesized clips. The previous policy missed both actionable requests in the six additional public recordings. The public Hinglish clips are off-topic controls. [Media credits](THIRD_PARTY.md) · [Earlier replay](FOLLOW_UP.md) · [Reproduction](REPRODUCE.md)

## Verify the included results

Use Python 3.11 or 3.12 from the repository root. These checks run without model downloads or a database.

```bash
python -m bench.verify_evidence
python -m bench.export_followup --verify
python -m bench.export_routes --verify
```

## Reproduce slot contention locally

```bash
docker compose up --build -d
curl --retry 20 --retry-all-errors --retry-delay 2 -fsS http://127.0.0.1:8000/health
python -m pip install -r requirements.txt
python -m repro.slot_race --rounds 100 --callers 8
docker compose exec -T db psql -U bench -d bench < sql/10_calendar_races.sql
```

Each round synchronizes eight independent requests for the same instant. Every request carries a different idempotency key. The control uses isolated replay ledgers. The second arm shares a calendar and enforces one booking per calendar and timestamp. Across 800 protected attempts the API returned 100 creates and 700 conflicts. A rejected reschedule retains the original slot. [Implementation and trade-offs](investigations/04_calendar_contention.md)

For installations created before calendar support, first run `docker compose exec -T db psql -U bench -d bench < data/002_calendars.sql`. New databases include this index automatically.

## Run one audio case

Use Python 3.11 or 3.12 on the host. Install and start Ollama on the same machine. The ASR model downloads on first use, Ollama needs a local tool-capable model, and Edge TTS uses an online speech service. The runner sends the reply text to TTS. Use dummy appointment data.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r agent/requirements.txt
ollama pull qwen3:4b
python -m agent.run bench/challenge/challenge-01.json
docker compose exec -T db psql -U bench -d bench < sql/check_run.sql
```

The example uses synthesized speech and a verified dummy session number. To let independent runs compete for the same calendar, append `--calendar 1da89c55-bb1f-48e7-b9e1-5a3462c13106` to the agent command on both runs. The script prints the run ID, writes `artifacts/<run_id>/trace.json`, and saves reply.mp3 with Edge TTS or reply.wav with local Piper on success. An upstream error records a stage error. A booking that succeeded before TTS failed remains visible in SQL. To use other models or hosts, set `ASR_MODEL`, `OLLAMA_MODEL`, `OLLAMA_URL`, `TTS_VOICE`, `BOOKING_API` or `DATABASE_URL`.

### Your first recording

Create `bench/private/`, put an English or Hinglish WAV there, and copy `bench/smoke.json` alongside it. Use a fresh case ID, a relative audio path, `source: "recorded"`, the correct language tag and an explicit reference time with UTC offset. Specify the expected phone, action and timestamp before running. For “kal shaam paanch baje”, the reference time makes “tomorrow at 5 pm” reproducible. For rescheduling, also supply `prior_slot` and `prior_phone`. Each replay receives a fresh run ID and a pre-existing booking for that case. The caller's existing appointment ID is provided as session context. Ground truth never enters the model prompt. Run `python -m agent.run bench/private/case.json`. Use the same unchanged manifest and audio for later versions. Use a new case ID if the source audio or annotations change.

## Architecture and evidence

1. **ASR** runs multilingual faster-whisper on CPU with INT8. The trace includes transcript, segment times and average log probabilities. These are model scores, not calibrated confidence probabilities. ASR latency excludes model loading.
2. **Intent extraction** checks for an explicit single request with a verified callback number. Other inputs fall back to Qwen through llama.cpp or Ollama. Both paths validate dates and callback information before calling a tool. An ambiguous or absent tool call produces a clarification or non-confirmation.
3. **Booking** validates E.164 phone and timezone-aware date/time. A tool call writes through FastAPI and reads the committed row back by ID and run/case scope. The reply is rendered from that row. Omitting a calendar leaves each benchmark replay isolated.
4. **Speech** renders the reply as a WAV with local Piper or as an MP3 with Edge TTS. The trace records reply text, TTS time and whether confirmation audio was generated. A file on disk establishes audio generation, not playback to a live caller.

The paired benchmark runs ten public source recordings and eight synthesized clips through four configurations. A further six public recordings were run once using the final configuration. It includes actionable bookings, reschedules with an existing appointment, and requests requiring clarification. A session phone is an explicit application input on selected cases. It is never silently filled from an expected value.

The five tables are `test_cases`, `runs`, `run_traces`, `bookings` and `webhook_logs`. Client attempts include timeouts and Pydantic 422 responses. The server log records requests reaching the write transaction and its chosen status; a 201 in that log alone does not prove delivery. Client request timings include network wait. Server transaction timings exclude the injected delay.

`sql/check_run.sql` returns per-case correctness and false confirmation flags. Correctness requires exactly one booking with the expected action, phone and instant. A fresh reschedule fixture has action `fixture`, so an untouched row cannot pass. A failed audio stage can leave the confirmation flag unknown. Synthetic and recorded runs have separate provenance. Attribution stays null until evidence, including human review of the audio, supports a cause.

## Reproduce a timeout after commit

```bash
ENABLE_TEST_FAULTS=1 docker compose up -d --build
bash repro/timeout_after_commit.sh
```

This controlled HTTP experiment requires cURL, Bash and the Compose database. The script compares two create requests under the same fault, with and without a stable key. It first checks that cURL really timed out and that a second DB connection already sees the committed row. It then retries and asserts two new rows in the unkeyed case and one in the keyed case. The measured reproduction and PostgreSQL row counts are in evidence/timeout.txt and evidence/03_idempotency_audit.csv. The experiment does not generate or evaluate speech.

A keyed operation takes a transaction-scoped PostgreSQL advisory lock. The booking change and the original successful response are committed in one transaction. The same key and normalized operation return the saved result; a different operation with that key returns 409. This also covers PATCH, where each distinct reschedule needs its own operation key. The fault delay happens after commit and only on a fresh successful write. Restart with `ENABLE_TEST_FAULTS=0 docker compose up -d` to restore normal mode.

## Checks

```bash
# Without the models or database, after installing requirements.txt
python -m unittest discover -s tests -v
# With the stack running
TEST_POSTGRES=1 python -m unittest discover -s tests -v
```

The GitHub Actions workflow starts PostgreSQL and FastAPI and runs the API integration checks and timeout script. The packaged results came from the measured local stack described in REPRODUCE.md. CI is supplied as a reproducibility aid.

[Ollama tool calling](https://docs.ollama.com/capabilities/tool-calling) · [faster-whisper](https://github.com/SYSTRAN/faster-whisper) · [Edge TTS](https://github.com/rany2/edge-tts)
