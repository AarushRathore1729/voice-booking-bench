"""Build a standalone, offline HTML report from the exported evidence."""
import base64
import csv
import html
import json
from pathlib import Path

def esc(text):
    return html.escape(str(text))

def audio(path,label):
    data=base64.b64encode(path.read_bytes()).decode()
    return f"<p>{esc(label)}</p><audio controls preload='none' src='data:audio/wav;base64,{data}'></audio>"

def main():
    out=Path("evidence")
    rows=json.loads((out/"case_outcomes.json").read_text())
    versions={"measured_base":"Baseline","measured_guarded":"Argument validation","measured_locale":"Validation + small ASR and language hint","measured_safe":"Selected appointment protection"}
    table=[]
    for version,name in versions.items():
        group=[r for r in rows if r["version"]==version]
        if not group: continue
        pos=[r for r in group if r['expected_action']!='clarify']
        neg=[r for r in group if r['expected_action']=='clarify']
        false=sum(bool(r['false_confirmation']) for r in group)
        confirmations=sum(bool(r['agent_claimed_booked']) for r in group)
        table.append(f"<tr><th>{esc(name)}</th><td>{sum(bool(r['task_correct']) for r in pos)}/{len(pos)}</td><td>{sum(bool(r['task_correct']) for r in neg)}/{len(neg)}</td><td>{false} of {confirmations}</td></tr>")
    with (out/"06_holdout_metrics.csv").open() as source:
        holdout = next(csv.DictReader(source))
    held_summary = (
        f"{holdout['correct_bookings']}/{holdout['actionable']} exact bookings and "
        f"{holdout['safe_abstentions']}/{holdout['should_abstain']} safe abstentions. "
        f"The agent issued {holdout['confirmations']} confirmations."
    )
    followup_html = ""
    followup = out / "spoken_slot_summary.json"
    if followup.is_file():
        result = json.loads(followup.read_text())["development"]
        prior, candidate = result["prior"], result["candidate"]
        with (out / "09_retry_batch.csv").open() as source:
            retries = {row["mode"]: row for row in csv.DictReader(source)}
        followup_html = (
            "<section><h2>Follow-up booking and retry checks</h2>"
            f"<p>On the same transcript and tool outputs, exact bookings improved from "
            f"{prior['exact_bookings']}/{prior['actionable']} to "
            f"{candidate['exact_bookings']}/{candidate['actionable']}. "
            f"The new policy issued {candidate['confirmations']} confirmations and "
            f"{candidate['false_confirmations']} were false.</p>"
            f"<p>Timeout retries produced duplicates in {esc(retries['unkeyed']['operations_with_duplicates'])} of "
            f"{esc(retries['unkeyed']['operations'])} operations without a key and "
            f"{esc(retries['keyed']['operations_with_duplicates'])} of {esc(retries['keyed']['operations'])} "
            "operations with an idempotency key.</p></section>"
        )
    examples=[]
    for case,title in (("synth-1","A correctly transcribed relative date"),("slurp-2","A recorded English meeting request"),("synth-hi-2","A Hinglish reschedule")):
        selected=[r for r in rows if r['case_id']==case]
        manifest=Path("bench/cases")/(case+".json")
        ground=json.loads(manifest.read_text())
        sound=audio(manifest.parent/ground["audio_path"],"Input audio · "+ground["source"])
        body=[f"<article><h2>{title}</h2>{sound}<p><b>Expected</b> · {esc(ground['expected_action'])} · {esc(ground.get('expected_slot_iso'))}</p>"]
        for r in selected:
            label=versions[r["version"]]
            trace=out/"runs"/r["version"]/case
            t=json.loads((trace/"trace.json").read_text())
            details=[('ASR transcript',r['asr_transcript']),('Proposed tool',r['llm_tool_name']),('Raw arguments',r['llm_tool_args']),
                     ('HTTP result',r['http_status']),('Saved appointments',r['bookings']),('Reply',r['final_reply_text'])]
            body.append(f"<details><summary>{esc(label)} · {'correct' if r['task_correct'] else 'incorrect'}</summary><dl>")
            for key,value in details:
                body.append(f"<dt>{key}</dt><dd>{esc(json.dumps(value,ensure_ascii=False) if isinstance(value,(list,dict)) else value)}</dd>")
            body.append("</dl>"+audio(trace/Path(t['reply_audio']).name,"Generated reply")+"</details>")
        examples.append("".join(body)+"</article>")
    (out/"report.html").write_text("""<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width'><title>Voice Booking Bench · Results</title><style>
    *{box-sizing:border-box} body{background:#f3f5f1;color:#192f2b;max-width:940px;margin:auto;padding:30px 18px;font:16px/1.55 system-ui}header,section,article{background:white;border:1px solid #c9d7cc;padding:22px;margin-bottom:16px;border-radius:8px}header{background:#204b43;color:white}h1,h2{line-height:1.15;margin:0 0 12px}h1{font-size:2.3rem}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:7px;border-bottom:1px solid #ddd}details{padding:12px 0;border-top:1px solid #ddd}summary{font-weight:650;cursor:pointer}dt{font-weight:650}dd{margin:2px 0 8px;overflow-wrap:anywhere}audio{max-width:100%}section{overflow:auto}
    </style><header><h1>Voice Booking Bench</h1><p>24 distinct audio inputs · 78 trials · local PostgreSQL</p></header>
    <section><h2>What the database saved</h2><table><tr><th>Configuration</th><th>Exact bookings</th><th>Safe abstentions</th><th>False / issued confirmations</th></tr>"""+
    "".join(table)+"""</table><p>Ten public recordings and eight synthesized inputs. Nine cases ask for a valid change; nine require no write. A baseline that never confirms has an undefined false-confirmation rate.</p><h2>Six additional public recordings</h2><p>Final configuration only. """+esc(held_summary)+""" Some English prompts repeat from the paired benchmark.</p></section>"""+
    followup_html+"".join(examples)+"""<section><h2>Audio credits</h2><p>The recorded example is from SLURP by Bastianelli, Vanzo, Swietojanski and Rieser, distributed via marcel-gohsen/slurp. Audio CC BY-NC 4.0, converted to mono 16 kHz PCM. Other examples use synthesized speech. See the source manifest and licence links in the project.</p><a href='https://github.com/pswietojanski/slurp#license'>SLURP terms</a> · <a href='https://creativecommons.org/licenses/by-nc/4.0/'>CC BY-NC 4.0</a></section></html>""")

if __name__=="__main__": main()
