# Included media

The software repository and audio corpora have distinct provenance. The third-party recordings retain their source licences. Review [public audio credits](bench/public/SOURCES.md) and [synthetic fixture provenance](bench/synthetic/README.md) before reusing the media. All 16 kHz public WAVs include a SHA-256 hash and original source locator in the manifest. Derived ASR transcripts and HTML previews that include those recordings accompany the same research evaluation.

Qwen, Whisper and Piper model weights are downloaded separately. The archive does not redistribute those weights. Model names, digests and runtime versions used for the measured results are in evidence/.

The routing challenge adds twelve synthesized English inputs using Piper Lessac low with the same model as the reply voice. [Scripts](bench/challenge_prompts.json) · [Voice model card](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/lessac/low/MODEL_CARD)
