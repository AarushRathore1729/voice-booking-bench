BEGIN;
CREATE TABLE test_cases (
 case_id text PRIMARY KEY, audio_path text NOT NULL, lang text NOT NULL,
 expected_action text NOT NULL CHECK(expected_action IN ('book','reschedule','clarify')),
 expected_phone text, expected_slot_iso timestamptz,
 reference_time timestamptz NOT NULL, audio_sha256 text NOT NULL, prior_slot timestamptz, prior_phone text,
 source text NOT NULL DEFAULT 'controlled-http'
);
CREATE TABLE runs (
 run_id uuid PRIMARY KEY, pipeline_version text NOT NULL, is_synthetic boolean NOT NULL,
 config jsonb NOT NULL DEFAULT '{}', created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE run_traces (
 run_id uuid REFERENCES runs, case_id text REFERENCES test_cases, turn_id integer NOT NULL DEFAULT 1,
 asr_transcript text, asr_ms double precision, asr_segments jsonb,
 llm_tool_name text, llm_tool_args jsonb, llm_ms double precision,
 http_status integer, http_attempts jsonb NOT NULL DEFAULT '[]', db_booking jsonb,
 final_reply_text text, agent_claimed_booked boolean, tts_ms double precision,
 reply_audio text, stage_error text, guard_decision text, first_divergence_stage text,
 PRIMARY KEY(run_id,case_id,turn_id)
);
CREATE TABLE bookings (
 booking_id uuid PRIMARY KEY, run_id uuid NOT NULL REFERENCES runs, case_id text NOT NULL REFERENCES test_cases,
 phone_e164 text NOT NULL, slot_iso timestamptz NOT NULL, last_action text NOT NULL,
 idempotency_key text UNIQUE, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX booking_scope ON bookings(run_id,case_id);
CREATE TABLE webhook_logs (
 log_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 run_id uuid NOT NULL REFERENCES runs, case_id text NOT NULL REFERENCES test_cases,
 attempt_no integer NOT NULL, idempotency_key text, request_payload jsonb NOT NULL,
 http_status integer NOT NULL, response_payload jsonb NOT NULL,
 original_success boolean NOT NULL DEFAULT false, latency_ms double precision NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX receipt_per_key ON webhook_logs(idempotency_key) WHERE original_success AND idempotency_key IS NOT NULL;
ALTER TABLE bookings ADD COLUMN IF NOT EXISTS calendar_id uuid;
CREATE UNIQUE INDEX IF NOT EXISTS one_slot_per_calendar
    ON bookings(calendar_id, slot_iso) WHERE calendar_id IS NOT NULL;
COMMIT;
