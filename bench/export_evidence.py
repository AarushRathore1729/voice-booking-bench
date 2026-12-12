"""Export database results and the referenced stage traces for a completed paired run."""
import csv
import json
from pathlib import Path
from booking_api.db import connect

def main():
    out=Path("evidence")
    out.mkdir(exist_ok=True)
    # Export into a new database per experiment so old trials do not enlarge the cohort.
    with connect() as db:
        for filename in sorted(Path("sql").glob("0*.sql")):
            cursor=db.execute(filename.read_text())
            rows=cursor.fetchall()
            fields=[col.name for col in cursor.description]
            with (out/(filename.stem+".csv")).open("w",newline="") as f:
                writer=csv.DictWriter(f,fieldnames=fields,lineterminator="\n");writer.writeheader()
                for row in rows:
                    writer.writerow({k:json.dumps(v,ensure_ascii=False,default=str) if isinstance(v,(dict,list)) else v for k,v in row.items()})
            if filename.stem=="04_case_outcomes":
                (out/"case_outcomes.json").write_text(json.dumps(rows,default=str,ensure_ascii=False,indent=2))
        rows=db.execute("""SELECT l.run_id,l.case_id,l.attempt_no,l.idempotency_key,l.request_payload,
        l.http_status,l.response_payload,l.original_success,l.latency_ms
        FROM webhook_logs l JOIN runs r USING(run_id)
        WHERE r.pipeline_version IN ('measured_base','measured_guarded','measured_locale','measured_safe','holdout_safe','spoken_slots','spoken_slot_replay','timeout_repro','retry_batch') ORDER BY l.log_id""").fetchall()
        (out/"webhooks.json").write_text(json.dumps(rows,ensure_ascii=False,default=str,indent=2))

if __name__=="__main__": main()
