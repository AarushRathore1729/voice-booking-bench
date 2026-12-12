# Measured environment

* PostgreSQL 17.12 native process and FastAPI served on loopback. The schema and API were the repository implementations. Docker Compose was provided for reproduction; Docker itself was not used for these measurements.
* Faster-whisper 1.2.1 on CPU INT8; CTranslate2 model directories from Systran/faster-whisper-tiny and Systran/faster-whisper-small. Beam 5 with word timestamps. The small run alone supplied en/hi as a language hint.
* Qwen2.5 1.5B, Ollama-distributed GGUF SHA-256 183715c435899236895da3869489cc30ac241476b4971a20285b1a462818a5b4. Scored runs used llama.cpp b13171, three CPU threads, seed 19, temperature 0. The local model was used on every trial.
* Piper 1.3.0 with Lessac low for local reply WAVs; PyAV 16.0.1 for audio decoding. The PyAV 19 API proved incompatible with this faster-whisper release. An Edge TTS attempt encountered a TLS certificate-chain error; the scored runs use Piper.
* PostgreSQL stored each run, tool attempt, scoped booking and final reply state. A generated audio file is evidence of synthesis only. None of the trials used PSTN, a live caller or a production CRM.
* No hosted GitHub deployment or Actions run is claimed. Backend integration tests ran against the actual native PostgreSQL/FastAPI service.

## Follow-up environment

The follow-up restored the original PostgreSQL snapshot and kept the same Whisper small, Piper voice, and Qwen GGUF, with llama.cpp b13171. The fresh audio checks used PyAV 16.1.0. The paired policy replay reused the archived ASR and Qwen tool traces. Both follow-up runs executed real FastAPI and PostgreSQL operations and synthesized fresh Piper replies. The bulk retries ran against the local API with eight workers. No latency comparison is claimed across these environments.

## Routing and calendar evaluation

The paired challenge used native PostgreSQL 17.12, the CPU Whisper small model, Qwen2.5 1.5B via llama.cpp b13171, and Piper Lessac low. The model weights matched the SHA-256 digests above and in model-sha256.txt. The calendar concurrency benchmark ran after the audio comparison. The API and database were tested again on a fresh schema, including a separate [two-run voice check](calendar-voice-smoke.csv) with the same WAV and shared calendar. The fresh smoke check is excluded from the measured database snapshot and comparative metrics.
