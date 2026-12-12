import os
from datetime import timezone
from time import perf_counter, sleep
from uuid import UUID, uuid4

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from psycopg.errors import UniqueViolation
from .db import connect
from .models import BookingWrite

app = FastAPI(title="Voice Booking Bench")

@app.get("/health")
def health():
    with connect() as db:
        db.execute("SELECT 1 FROM webhook_logs LIMIT 0")
    return {"status":"ready"}

@app.get("/bookings/{booking_id}")
def get_booking(booking_id: UUID, run_id: UUID, case_id: str):
    with connect() as db:
        row = db.execute("SELECT * FROM bookings WHERE booking_id=%s AND run_id=%s AND case_id=%s",
                         (booking_id,run_id,case_id)).fetchone()
    if not row:
        raise HTTPException(404,"booking missing in this replay")
    return row

def persist_booking(db, body, target, key, calendar_id):
    if target:
        row = db.execute(
            """UPDATE bookings SET slot_iso=%s, last_action='reschedule'
               WHERE booking_id=%s AND run_id=%s AND case_id=%s AND phone_e164=%s
               RETURNING booking_id""",
            (body.slot_iso, target, body.run_id, body.case_id, body.phone_e164),
        ).fetchone()
        if not row:
            return 404, {"detail": "appointment or caller mismatch"}
        return 200, {"booking_id": str(target)}

    booking_id = uuid4()
    db.execute(
        """INSERT INTO bookings(booking_id, run_id, case_id, phone_e164, slot_iso,
                                 last_action, idempotency_key, calendar_id)
           VALUES(%s,%s,%s,%s,%s,'book',%s,%s)""",
        (booking_id, body.run_id, body.case_id, body.phone_e164, body.slot_iso, key, calendar_id),
    )
    return 201, {"booking_id": str(booking_id)}


def write(body, target, key, delay, attempt):
    faults = os.getenv("ENABLE_TEST_FAULTS") == "1"
    if not key and not faults:
        raise HTTPException(400,"X-Idempotency-Key required")
    if delay and not faults:
        raise HTTPException(400,"test faults disabled")
    if (key is not None and not 1 <= len(key) <= 200) or not 0 <= delay <= 5 or attempt < 1:
        raise HTTPException(400,"invalid attempt, key or delay")
    from psycopg.types.json import Jsonb
    start = perf_counter()
    action = "reschedule" if target else "book"
    payload = {**body.model_dump(mode="json"), "action":action,
               "slot_iso":body.slot_iso.astimezone(timezone.utc).isoformat(),"target":str(target) if target else None}
    original = False
    with connect() as db:
        context = db.execute(
            """SELECT config->>'calendar_id' AS calendar_id FROM runs, test_cases
               WHERE run_id=%s AND case_id=%s""", (body.run_id, body.case_id)
        ).fetchone()
        if not context:
            raise HTTPException(404, "unknown run or test case")
        receipt = None
        if key:
            db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (key,))
            receipt = db.execute("SELECT request_payload,response_payload FROM webhook_logs WHERE idempotency_key=%s AND original_success",(key,)).fetchone()
        if receipt:
            if receipt["request_payload"] == payload:
                status,result = 200,receipt["response_payload"]
            else:
                status,result = 409,{"detail":"key reused for different operation"}
        else:
            # The nested transaction is a savepoint. Roll back only the conflicting
            # write, retaining the outer transaction for the HTTP audit record.
            try:
                with db.transaction():
                    status, result = persist_booking(db, body, target, key, context["calendar_id"])
                original = status in (200, 201)
            except UniqueViolation as exc:
                if exc.diag.constraint_name != "one_slot_per_calendar":
                    raise
                status, result = 409, {"detail": "slot already occupied"}
        db.execute("""INSERT INTO webhook_logs(run_id,case_id,attempt_no,idempotency_key,request_payload,http_status,
                   response_payload,original_success,latency_ms) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                   (body.run_id,body.case_id,attempt,key,Jsonb(payload),status,Jsonb(result),original,(perf_counter()-start)*1000))
    # The transaction, including the receipt, has committed before the injected delay.
    if original and delay:
        sleep(delay)
    return JSONResponse(result,status_code=status)

@app.post("/bookings")
def book(body: BookingWrite, x_idempotency_key: str|None=Header(None), x_test_delay: float=Header(0), x_attempt: int=Header(1)):
    return write(body,None,x_idempotency_key,x_test_delay,x_attempt)

@app.patch("/bookings/{booking_id}")
def reschedule(booking_id: UUID, body: BookingWrite, x_idempotency_key: str|None=Header(None), x_test_delay: float=Header(0), x_attempt: int=Header(1)):
    return write(body,booking_id,x_idempotency_key,x_test_delay,x_attempt)
