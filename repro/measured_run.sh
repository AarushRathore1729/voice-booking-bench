#!/usr/bin/env bash
# Requires a fresh benchmark database, healthy API, local chat server and the two model paths.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${ASR_MODEL:?Set ASR_MODEL to the downloaded faster-whisper-tiny directory}"
: "${PIPER_MODEL:?Set PIPER_MODEL to the Lessac low ONNX file}"
: "${LOCAL_CHAT_URL:?Set LOCAL_CHAT_URL to the local chat completions URL}"
export OLLAMA_MODEL="${OLLAMA_MODEL:-qwen2.5:1.5b}"
mkdir -p artifacts/rerun
python -m bench.run_benchmark --version measured_base --index artifacts/rerun/baseline.jsonl
python -m bench.run_benchmark --version measured_guarded --index artifacts/rerun/guarded.jsonl
if [[ -n "${SMALL_ASR_MODEL:-}" ]]; then
    ASR_MODEL="$SMALL_ASR_MODEL" python -m bench.run_benchmark --version measured_locale --index artifacts/rerun/locale.jsonl
    ASR_MODEL="$SMALL_ASR_MODEL" python -m bench.run_benchmark --version measured_safe --index artifacts/rerun/safe.jsonl
    ASR_MODEL="$SMALL_ASR_MODEL" python -m bench.run_benchmark --version holdout_safe --cases bench/holdout --index artifacts/rerun/holdout.jsonl
fi
python -m bench.export_evidence
