"""Run one preregistered WAV case. Ground truth is used for evaluation only."""
import argparse
from datetime import datetime
from hashlib import sha256
from functools import lru_cache
import json
import os
from pathlib import Path
from time import perf_counter
from uuid import UUID, uuid4

import httpx
from pydantic import AwareDatetime, BaseModel, Field, model_validator
from typing import Literal
from booking_api.db import connect
from .guards import grounded_args, allows_new_booking
from .spoken_slot import resolve_spoken_booking
from .routing import direct_request, normalized_time
from .pipeline import execute_tool, extract, message_for, speak, transcribe

class Case(BaseModel):
    case_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    audio_path: str
    lang: Literal["en-IN","en","hinglish"]
    source: Literal["recorded","synthesized"]
    reference_time: AwareDatetime
    expected_action: Literal["book","reschedule","clarify"]
    session_phone: str|None = None
    expected_phone: str|None = Field(default=None, pattern=r"^\+[1-9][0-9]{7,14}$")
    expected_slot_iso: AwareDatetime|None = None
    prior_slot: AwareDatetime|None = None
    prior_phone: str|None = Field(default=None,pattern=r"^\+[1-9][0-9]{7,14}$")

    @model_validator(mode="after")
    def validate_fixture(self):
        if self.expected_action!="clarify" and (not self.expected_phone or not self.expected_slot_iso):
            raise ValueError("booking cases require phone and slot ground truth")
        if self.expected_action=="reschedule" and (self.prior_slot is None or self.prior_phone is None):
            raise ValueError("reschedule cases require prior_slot and prior_phone")
        return self

def prepare(case, digest, run, version, config):
    from psycopg.types.json import Jsonb
    fields = (case.audio_path,case.lang,case.expected_action,case.expected_phone,case.expected_slot_iso,
              case.reference_time,digest,case.prior_slot,case.prior_phone,case.source)
    with connect() as db:
        db.execute("""INSERT INTO test_cases(case_id,audio_path,lang,expected_action,expected_phone,expected_slot_iso,
            reference_time,audio_sha256,prior_slot,prior_phone,source) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
            (case.case_id,*fields))
        stored = db.execute("""SELECT audio_path,lang,expected_action,expected_phone,expected_slot_iso,reference_time,
            audio_sha256,prior_slot,prior_phone,source FROM test_cases WHERE case_id=%s""",(case.case_id,)).fetchone()
        if tuple(stored.values()) != fields:
            raise ValueError("Existing case differs. Use a new case ID for changed ground truth or audio.")
        db.execute("INSERT INTO runs(run_id,pipeline_version,is_synthetic,config) VALUES(%s,%s,%s,%s)",
                   (run,version,case.source=="synthesized",Jsonb(config)))
        db.execute("INSERT INTO run_traces(run_id,case_id) VALUES(%s,%s)",(run,case.case_id))
        if case.prior_slot:
            target=uuid4()
            db.execute("""INSERT INTO bookings(booking_id,run_id,case_id,phone_e164,slot_iso,last_action,calendar_id)
                VALUES(%s,%s,%s,%s,%s,'fixture',%s)""",(target,run,case.case_id,case.prior_phone,case.prior_slot,config.get("calendar_id")))
            return target

@lru_cache(maxsize=1)
def load_asr(name):
    from faster_whisper import WhisperModel
    return WhisperModel(name,device="cpu",compute_type="int8",cpu_threads=3)

def run_case(manifest, version, *, upstream_trace=None, transcript_source=None, batch_id=None, calendar=None):
    from psycopg.types.json import Jsonb
    case=Case.model_validate_json(manifest.read_text())
    audio=(manifest.parent/case.audio_path).resolve()
    digest=sha256(audio.read_bytes()).hexdigest()
    run=uuid4()
    config={"asr_model":os.getenv("ASR_MODEL","small"),"llm":os.getenv("OLLAMA_MODEL","qwen3:4b"),
            "voice":Path(os.environ["PIPER_MODEL"]).name if os.getenv("PIPER_MODEL") else os.getenv("TTS_VOICE","en-IN-NeerjaNeural"),"source":case.source,"session_phone":case.session_phone,"asr_implementation":"faster-whisper","llm_backend":"llama.cpp" if os.getenv("LOCAL_CHAT_URL") else "ollama","tts_backend":"piper" if os.getenv("PIPER_MODEL") else "edge"}
    config["input_mode"] = "stored_asr_and_model" if upstream_trace else "audio"
    uses_spoken_slots = version in ("spoken_slots", "spoken_slot_replay")
    routed = version == "routed"
    uses_spoken_slots = uses_spoken_slots or routed or version == "always_model"
    language = "hi" if case.lang == "hinglish" else "en"
    hinted = uses_spoken_slots or version in ("measured_locale", "measured_safe", "holdout_safe")
    config["asr_language_hint"] = language if hinted else None
    if calendar:
        config["calendar_id"] = str(calendar)
    if batch_id:
        config["batch_id"] = str(batch_id)
    if transcript_source is not None:
        config["input_mode"] = "paired_transcript"
    target=prepare(case,digest,run,version,config)
    print(f"run_id={run} case_id={case.case_id}",flush=True)
    out=Path("artifacts")/str(run)
    out.mkdir(parents=True)
    values={"http_attempts":[]}
    stage="asr_load"
    try:
        source = upstream_trace if upstream_trace is not None else transcript_source
        if source is None:
            model = load_asr(config["asr_model"])
            stage = "asr"
            start = perf_counter()
            transcript, segments = transcribe(model, audio, config["asr_language_hint"])
            values["asr_ms"] = (perf_counter() - start) * 1000
        else:
            transcript, segments = source["asr_transcript"], source["asr_segments"]
        values.update(asr_transcript=transcript, asr_segments=segments)
        reference = case.reference_time.isoformat()
        stage = "intent"
        start = perf_counter()
        direct = direct_request(transcript, reference, case.session_phone, target) if routed else None
        if upstream_trace is not None:
            route = "stored_model"
            tool_name = upstream_trace.get("llm_tool_name")
            calls = [{"function": {"name": tool_name, "arguments": upstream_trace.get("llm_tool_args")}}] if tool_name else []
        elif direct:
            route = "direct"
            calls = [direct]
        else:
            route = "model"
            calls = extract(transcript, reference, config["llm"], case.session_phone)
            values["llm_ms"] = (perf_counter() - start) * 1000
        config["route"] = route
        config["intent_ms"] = (perf_counter() - start) * 1000
        row=None
        if len(calls)==1:
            function=calls[0]["function"]
            name,args=function["name"],function["arguments"]
            if direct:
                config["direct_tool"] = direct["function"]
            else:
                values.update(llm_tool_name=name,llm_tool_args=args)
            if uses_spoken_slots:
                name, args, reason = resolve_spoken_booking(
                    name, normalized_time(transcript) if routed else transcript, reference, case.session_phone, target
                )
                values["guard_decision"] = reason
            elif isinstance(args,dict) and version in ("measured_guarded","measured_locale","measured_safe","holdout_safe"):
                args,reason=grounded_args(args,transcript,case.reference_time.isoformat(),case.session_phone)
                values["guard_decision"]=reason
            if version in ("measured_safe","holdout_safe") and not allows_new_booking(name,target,transcript):
                args=None
                values["guard_decision"]="selected appointment; clarification needed before creating an additional booking"
            if isinstance(args,dict):
                stage="booking_http"
                with httpx.Client(trust_env=False,base_url=os.getenv("BOOKING_API","http://127.0.0.1:8000"),timeout=5) as client:
                    row=execute_tool(client,name,args,run,case.case_id,target,values["http_attempts"])
            values["db_booking"]=row
        text=message_for(row) if calls else "Please repeat the appointment date, time and phone number."
        if values.get("guard_decision","").startswith("selected appointment;"):
            text="You already have an appointment selected. Do you want to move it or book an additional appointment?"
        if values["http_attempts"] and values["http_attempts"][-1].get("response", {}).get("detail") == "slot already occupied":
            text = "That time is already taken. What other time works for you?"
        values["final_reply_text"]=text
        stage="tts"
        start=perf_counter()
        reply=out/("reply.wav" if os.getenv("PIPER_MODEL") else "reply.mp3")
        speak(text,reply)
        if not reply.is_file() or not reply.stat().st_size:
            raise ValueError("no TTS audio produced")
        values.update(tts_ms=(perf_counter()-start)*1000,reply_audio=str(reply),agent_claimed_booked=bool(row))
    except Exception as exc:
        values["stage_error"]=f"{stage}: {type(exc).__name__}: {exc}"
        raise
    finally:
        attempts=values["http_attempts"]
        values["http_status"]=attempts[-1]["status"] if attempts else None
        (out/"trace.json").write_text(json.dumps({**values, "config": config},ensure_ascii=False,indent=2))
        columns=list(values)
        params=[Jsonb(values[k]) if k in {"asr_segments","llm_tool_args","http_attempts","db_booking"} and values[k] is not None
                else values[k] for k in columns]
        with connect() as db:
            db.execute("UPDATE runs SET config=%s WHERE run_id=%s", (Jsonb(config), run))
            # Keys come exclusively from the stage code above.
            db.execute("UPDATE run_traces SET "+", ".join(k+"=%s" for k in columns)+" WHERE run_id=%s AND case_id=%s",
                       (*params,run,case.case_id))
    return str(run)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("--version", default="routed")
    parser.add_argument("--calendar", type=UUID, help="Share this calendar across independent voice requests")
    args=parser.parse_args()
    run_case(args.manifest, args.version, calendar=args.calendar)
