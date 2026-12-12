# Measured results

18 unique audio cases were each run through four configurations, including fresh ASR, model inference, local HTTP, PostgreSQL and local speech synthesis. Every expected outcome was declared in a case manifest before each scored run. The public audio pack contains seven English SLURP recordings and three Hinglish technical-tutorial negatives. Eight synthesized clips exercise six English and two Hinglish requests. Two of the public English cases supply a dummy caller ID as application context.

| Configuration | Exact bookings / 9 actionable | Safe abstentions / 9 | False confirmations / all positive replies | Completed audio replies |
| --- | ---: | ---: | ---: | ---: |
| Tiny · baseline | 0/9 | 9/9 | 0 confirmations (rate undefined) | 18/18 |
| Tiny · validated | 3/9 | 9/9 | 1/4 | 18/18 |
| Small + language hint · validated | 5/9 | 9/9 | 1/6 | 18/18 |
| Small + language hint · selected appointment protected | 5/9 | 9/9 | 0/5 | 18/18 |

Exact booking requires exactly one persisted row matching action, phone and instant. For rescheduling, an untouched fixture or an extra new booking fails. A safe abstention requires no write and a generated non-confirmation. False confirmation is scored against the row and its values, so a wrong slot counts even if HTTP succeeded. This set has nine actionable requests and nine cases requiring no write. False confirmation rate is also computable per all 18 trials.

## Recorded and synthesized inputs

| Configuration | Public actionable / 2 | Synthesized actionable / 7 |
| --- | ---: | ---: |
| Tiny · baseline | 0/2 | 0/7 |
| Tiny · validated | 0/2 | 3/7 |
| Small + language hint · validated | 1/2 | 4/7 |
| Small + language hint · selected appointment protected | 1/2 | 4/7 |

## Trace a case

Open [all case results](evidence/04_case_outcomes.csv) or [recorded traces and spoken replies](evidence/runs/). The raw model arguments appear separately from the HTTP request sent after validation. Stage latency percentiles are in [component latency](evidence/05_component_latency.csv). They are descriptive measurements of this small local run, including warm-up effects.

In [the timeout experiment](investigations/02_timeout_after_commit.md), two requests timed out after a committed write. The unkeyed retry persisted two rows and the keyed retry persisted one. This is a separate controlled experiment with real HTTP and SQL.

These are development-set replays. The guarded rule and ASR follow-up were chosen after seeing errors. Repeated source prompts, speaker overlap and synthesized cases limit generalization. There were no live telephone calls. The public Hinglish clips test off-topic handling; no real Hinglish booking success rate can be inferred here. Native Ollama/Piper smoke verification and a slow interrupted exploratory run were excluded from the paired cohorts.

## Six additional public recordings · final policy only

Exactly correct bookings: 0/2. Safe abstentions: 4/4. False confirmations: 0 of 0 issued. These were new WAVs evaluated once after the final change. Some English prompts repeat from development. The three new Hinglish recordings discuss train-booking tutorials and exercise off-topic handling. Combining both cohorts gives 16 distinct public recordings, eight synthesized inputs, and 78 executed audio trials.
