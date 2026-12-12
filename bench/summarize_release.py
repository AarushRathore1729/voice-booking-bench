from pathlib import Path
import json,csv,shutil
root=Path('evidence'); rows=json.loads((root/'case_outcomes.json').read_text())
versions={'measured_base':'Tiny · baseline','measured_guarded':'Tiny · validated','measured_locale':'Small + language hint · validated','measured_safe':'Small + language hint · selected appointment protected'}
names=list(versions)
lines=['# Measured results','', '18 unique audio cases were each run through four configurations, including fresh ASR, model inference, local HTTP, PostgreSQL and local speech synthesis. Every expected outcome was declared in a case manifest before each scored run. The public audio pack contains seven English SLURP recordings and three Hinglish technical-tutorial negatives. Eight synthesized clips exercise six English and two Hinglish requests. Two of the public English cases supply a dummy caller ID as application context.','','| Configuration | Exact bookings / 9 actionable | Safe abstentions / 9 | False confirmations / all positive replies | Completed audio replies |','| --- | ---: | ---: | ---: | ---: |']
for v in names:
 cohort=[r for r in rows if r['version']==v]; assert len(cohort)==18 and len({r['case_id'] for r in cohort})==18
 pos=[r for r in cohort if r['expected_action']!='clarify']
 neg=[r for r in cohort if r['expected_action']=='clarify']
 assert len(pos)==len(neg)==9
 completed=confirm=false=0
 for r in cohort:
  src=Path('artifacts')/r['run_id']; dst=root/'runs'/r['version']/r['case_id']
  dst.mkdir(parents=True,exist_ok=True)
  shutil.copy2(src/'trace.json',dst/'trace.json')
  t=json.loads((dst/'trace.json').read_text())
  if t.get('reply_audio'):
   audio=Path(t['reply_audio']);shutil.copy2(audio,dst/audio.name);completed+=1
  confirm+=bool(r['agent_claimed_booked']);false+=bool(r['false_confirmation'])
 f=f'{false}/{confirm}' if confirm else '0 confirmations (rate undefined)'
 lines.append(f"| {versions[v]} | {sum(bool(r['task_correct']) for r in pos)}/9 | {sum(bool(r['task_correct']) for r in neg)}/9 | {f} | {completed}/18 |")
lines+=['','Exact booking requires exactly one persisted row matching action, phone and instant. For rescheduling, an untouched fixture or an extra new booking fails. A safe abstention requires no write and a generated non-confirmation. False confirmation is scored against the row and its values, so a wrong slot counts even if HTTP succeeded. This set has nine actionable requests and nine cases requiring no write. False confirmation rate is also computable per all 18 trials.','', '## Recorded and synthesized inputs','','| Configuration | Public actionable / 2 | Synthesized actionable / 7 |','| --- | ---: | ---: |']
for v in names:
 pos=[r for r in rows if r['version']==v and r['expected_action']!='clarify']
 lines.append(f"| {versions[v]} | {sum(bool(r['task_correct']) for r in pos if r['source']=='recorded')}/2 | {sum(bool(r['task_correct']) for r in pos if r['source']=='synthesized')}/7 |")
lines+=['','## Trace a case','','Open [all case results](evidence/04_case_outcomes.csv) or [recorded traces and spoken replies](evidence/runs/). The raw model arguments appear separately from the HTTP request sent after validation. Stage latency percentiles are in [component latency](evidence/05_component_latency.csv). They are descriptive measurements of this small local run, including warm-up effects.','','In [the timeout experiment](investigations/02_timeout_after_commit.md), two requests timed out after a committed write. The unkeyed retry persisted two rows and the keyed retry persisted one. This is a separate controlled experiment with real HTTP and SQL.','','These are development-set replays. The guarded rule and ASR follow-up were chosen after seeing errors. Repeated source prompts, speaker overlap and synthesized cases limit generalization. There were no live telephone calls. The public Hinglish clips test off-topic handling; no real Hinglish booking success rate can be inferred here. Native Ollama/Piper smoke verification and a slow interrupted exploratory run were excluded from the paired cohorts.']
Path('RESULTS.md').write_text('\n'.join(lines)+'\n')

holdout_file=root/"07_holdout_outcomes.csv"
if holdout_file.is_file():
    held=list(csv.DictReader(holdout_file.open()))
    assert len(held)==6 and len({r["case_id"] for r in held})==6
    actionable=[r for r in held if r["expected_action"]!="clarify"]
    abstain=[r for r in held if r["expected_action"]=="clarify"]
    good=lambda r:r["task_correct"]=="True"
    confirmations=sum(r["agent_claimed_booked"]=="True" for r in held)
    false=sum(r["false_confirmation"]=="True" for r in held)
    for r in held:
        source=Path("artifacts")/r["run_id"]
        dest=root/"runs"/"holdout_safe"/r["case_id"]
        dest.mkdir(parents=True,exist_ok=True)
        for f in ("trace.json","reply.wav"):shutil.copy2(source/f,dest/f)
    with Path("RESULTS.md").open("a") as f:
        f.write("\n## Six additional public recordings · final policy only\n\n")
        f.write(f"Exactly correct bookings: {sum(map(good,actionable))}/{len(actionable)}. Safe abstentions: {sum(map(good,abstain))}/{len(abstain)}. False confirmations: {false} of {confirmations} issued. ")
        f.write("These were new WAVs evaluated once after the final change. Some English prompts repeat from development. The three new Hinglish recordings discuss train-booking tutorials and exercise off-topic handling. Combining both cohorts gives 16 distinct public recordings, eight synthesized inputs, and 78 executed audio trials.\n")
