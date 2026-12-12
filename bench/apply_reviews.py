"""Apply evidence-backed manual annotations by exact run UUID, preserving all other rows."""
import csv
from pathlib import Path
from booking_api.db import connect

def main():
    with Path("evidence/reviewed_divergences.csv").open() as src, connect() as db:
        for item in csv.DictReader(src):
            if item["stage"] not in {"asr","llm_extraction","api_contract","reply_hallucination","undetermined"}:
                raise ValueError("Unknown review stage")
            db.execute("""UPDATE run_traces SET first_divergence_stage=%s WHERE run_id=%s AND case_id=%s""",
                       (item["stage"],item["run_id"],item["case_id"]))

if __name__=="__main__":
    main()
