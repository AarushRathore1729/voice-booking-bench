# Reproduce the measured stack

The self-contained repo includes speech fixtures, reference annotations, traces and results. Model weights and PostgreSQL are separate dependencies. Use Python 3.12, a CTranslate2-compatible CPU, Git or cURL, and Docker Compose or a local PostgreSQL installation.

1. Initialize PostgreSQL with data/schema.sql and start FastAPI. The Compose instructions in README.md set up both. The measured run used native PostgreSQL 17.12 and the same FastAPI implementation. To run natively, set DATABASE_URL, apply the schema with psql, and start uvicorn booking_api.main:app on a loopback port. Set BOOKING_API if the port is not 8000.
2. Install agent/requirements.txt in a Python environment. The measured stack used faster-whisper 1.2.1, PyAV 16.0.1, Piper 1.3.0 and psycopg 3.3.10. The PyAV upper bound avoids an observed API incompatibility with PyAV 19.
3. Download the multilingual [CTranslate2 Whisper tiny weights](https://huggingface.co/Systran/faster-whisper-tiny). Set ASR_MODEL to the directory containing model.bin, config.json, vocabulary.txt and tokenizer.json. The run used CPU INT8, three inference threads, beam size 5 and automatic language detection.
4. Download [en_US-lessac-low.onnx and its adjacent .onnx.json](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/lessac/low). Set PIPER_MODEL to the .onnx path. Piper writes WAV replies locally. The optional Edge backend requires internet and writes MP3.
5. The scored configurations used [llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b13171) as the local model server. The model was the Qwen2.5 1.5B Instruct quantization distributed by Ollama under qwen2.5:1.5b, GGUF SHA-256 183715c435899236895da3869489cc30ac241476b4971a20285b1a462818a5b4. After pulling with Ollama, point MODEL_GGUF to that downloaded blob. Run:

   ```bash
   llama-server --model "$MODEL_GGUF" --port 18082 --ctx-size 4096 -t 3 -tb 3 --jinja --parallel 1
   ```

6. In a second terminal set LOCAL_CHAT_URL=http://127.0.0.1:18082/v1/chat/completions and OLLAMA_MODEL=qwen2.5:1.5b. Run bash repro/measured_run.sh in a fresh database to execute the two tiny-model configurations. The model receives the reference clock and any supplied caller ID. It never receives expected action, time, or expected phone. The first candidate uses the same models and decoding settings and adds validation of proposed tool arguments. Temperature is zero with seed 19.
7. Use the CSV exports to check outcomes or run the SQL directly. The per-case index is created exclusively to prevent overwriting an earlier run accidentally. Use a fresh database for comparisons; the SQL groups runs by measured configuration.

The additional measured_locale configuration retains the booking guard and evaluates multilingual Whisper small with a known input-language hint (en for English, hi for Hinglish). Set SMALL_ASR_MODEL to the downloaded [Whisper small directory](https://huggingface.co/Systran/faster-whisper-small) before running the script to include the third and fourth configurations and replay six additional public recordings through the fourth configuration. This intervention changes both model size and language hint; the comparison does not separate their individual effects.

An earlier unscored smoke run used Ollama's native chat server directly and a synthesized WAV with a spoken digit sequence; it is documented in investigations/. To use this optional backend, leave LOCAL_CHAT_URL unset and start Ollama. Outputs and latency can differ across backends and processors.

After all four versions and the additional recorded trials complete, run `python -m bench.summarize_release`, `python -m bench.report` and `python -m bench.verify_evidence` to copy the generated replies, rebuild the report and verify the 72 paired development trials and six additional recorded trials. Reproduction may yield different ASR/model choices; the exported evidence captures this particular run. The seven SQL exports can also be used independently.

The final measured_safe configuration retains the larger ASR and previous argument checks and changes one booking policy. If a booking is already selected, a proposed new booking needs an explicit request for an additional appointment. Otherwise the agent asks whether to move or add. The measured-run script includes this fourth configuration when SMALL_ASR_MODEL is set. 

## Inspect the actual database without running models

Use a new empty PostgreSQL 17 database. Restore the included SQL dump with `gzip -dc evidence/postgres-snapshot.sql.gz | psql -v ON_ERROR_STOP=1 "$EMPTY_DATABASE_URL"`. Then run `psql "$EMPTY_DATABASE_URL" -f sql/01_metrics_by_version.sql` and `psql "$EMPTY_DATABASE_URL" -f sql/03_idempotency_audit.sql`. The dump includes exploratory, repro and integration-test rows as well as the scored audio runs. The metrics SQL filters to exactly the four measured development cohorts. See sql/06_holdout_metrics.sql for the six additional audio trials. The restore check compares all eight version-by-source aggregate rows against the export.

## Reproduce the follow-up

Use the same Whisper small and Qwen configuration. Run `python -m agent.run bench/cases/synth-2.json --version spoken_slots` and repeat for `slurp-72.json` and `synth-5.json` to exercise both recovered bookings and the abstention from fresh audio. The new policy is also the default when no version is passed.

Run `python -m bench.replay_traces` against a fresh benchmark database to replay the bundled ASR and model outputs through the new policy. For the packaged matched comparison, restore the database dump into an empty PostgreSQL instance and run `psql "$EMPTY_DATABASE_URL" -f sql/08_spoken_slot_comparison.sql`. The restore includes the previous and revised cohorts. Use the packaged verifier with `python -m bench.verify_evidence` and `python -m bench.export_followup --verify`.

Start the local API with faults enabled, then run `python -m repro.retry_batch --per-mode 50 --workers 8` to test timeout-after-commit retries. The script prints a batch ID for the SQL audit in `sql/09_retry_batch.sql`.

## Routing and concurrency

The supplied 12 challenge WAVs were generated with the Piper Lessac low voice. Their English [scripts and expected outcomes](bench/challenge_prompts.json) include seven appointment changes and five cases requiring no write. The verified phone comes from session context. Use the bundled WAVs to preserve the measured sample hashes. The source generator is `python -m bench.build_challenge`.

In a fresh database initialized by the current schema, use the local stack above with ASR_MODEL set to Whisper small, PIPER_MODEL set to Lessac low, and the Qwen 1.5B llama.cpp server running. Start the FastAPI service and run the following from the root of an extracted copy. The exporters replace that copy's comparison outputs.

```bash
python -m bench.compare_routes
python -m repro.slot_race --rounds 100 --callers 8
python -m bench.export_routes
python -m bench.export_routes --verify
python -m bench.route_report
```

The two policies alternate order. A pair shares one Whisper transcript, and each runs HTTP and Piper independently as needed. The control always invokes Qwen. The routed policy adds time normalization for day periods, spoken minutes and noon, and handles explicit requests with a verified phone directly. Other requests still go to the model. The comparison measures the combined change. Intent time starts after transcription and ends before final validation and the HTTP call. The aggregate is sensitive to machine load, response length and prompt caching.

The original 12 pairs included one missed actionable request in both policies. In case 07 the model produced no single usable tool call for a request to keep the current appointment and add another. This fixture scores the requested new row only. The previous appointment is mentioned in speech and has no stored fixture in this case. The controlled race uses eight callers, one half-hour start time per round, and 100 rounds per policy. Run the two workloads sequentially to avoid CPU interference.

To inspect the measured PostgreSQL snapshot independently, restore it into a new database as described above and run the queries in `sql/10_calendar_races.sql` and `sql/11_route_trials.sql`. The report generator expects one completed routing batch.
