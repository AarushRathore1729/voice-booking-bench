import asyncio
import json
from datetime import datetime
from time import perf_counter
import os
from zoneinfo import ZoneInfo

import httpx

PARAMS = {"type":"object","required":["phone_e164","slot_iso"],"properties":{
    "phone_e164":{"type":"string","description":"Phone number in E.164 format"},
    "slot_iso":{"type":"string","description":"Requested appointment timestamp including UTC offset"}}}
TOOLS = [{"type":"function","function":{"name":action,"description":description,"parameters":PARAMS}}
         for action,description in (("book","Create a new appointment"),("reschedule","Move the current appointment"))]

def transcribe(model, path, language=None):
    segments,_ = model.transcribe(str(path),beam_size=5,word_timestamps=True,language=language)
    rows = [{"start":s.start,"end":s.end,"text":s.text,"avg_logprob":s.avg_logprob} for s in segments]
    return " ".join(s["text"].strip() for s in rows), rows

def extract(text, reference, model, session_phone=None):
    message = (f"Reference date and time: {reference}. Interpret relative dates in Asia/Kolkata. "
               "Use the caller's final corrected request. Return one tool call only when action, date, "
               "time and phone are clear. Otherwise ask for clarification. Indian national numbers use +91.")
    if session_phone:
        message += f" The caller's verified callback number is {session_phone}. Use it unless the caller provides another number."
    messages=[{"role":"system","content":message},{"role":"user","content":text}]
    if os.getenv("LOCAL_CHAT_URL"):
        with httpx.Client(trust_env=False,timeout=120) as llm:
            response=llm.post(os.environ["LOCAL_CHAT_URL"],json={
                "messages":messages,"tools":TOOLS,"tool_choice":"auto","model":model,
                "temperature":0,"seed":19,"max_tokens":160})
        response.raise_for_status()
        calls=response.json()["choices"][0]["message"].get("tool_calls") or []
        for call in calls:
            args=call["function"]["arguments"]
            if isinstance(args,str):
                try:
                    call["function"]["arguments"]=json.loads(args)
                except ValueError:
                    pass  # Preserve malformed output for inspection; never send it to the API.
        return calls
    url = os.getenv("OLLAMA_URL","http://127.0.0.1:11434")+"/api/chat"
    with httpx.Client(trust_env=False) as llm:
        response = llm.post(url,json={"model":model,"messages":[{"role":"system","content":message},
                          {"role":"user","content":text}],"tools":TOOLS,"stream":False,"options":{"temperature":0,"num_predict":160,"num_thread":4,"seed":19}},timeout=120)
    response.raise_for_status()
    return response.json()["message"].get("tool_calls",[])

def execute_tool(client, action, args, run, case, target, attempts):
    if action not in ("book","reschedule") or (action=="reschedule" and not target):
        return None
    key = f"{run}:{case}:1"
    method,path = ("POST","/bookings") if action=="book" else ("PATCH",f"/bookings/{target}")
    body = {**args,"run_id":str(run),"case_id":case}
    for n in (1,2):
        begin=perf_counter()
        try:
            response=client.request(method,path,json=body,headers={"X-Idempotency-Key":key,"X-Attempt":str(n)})
        except httpx.TimeoutException:
            attempts.append({"attempt":n,"status":None,"error":"timeout","ms":(perf_counter()-begin)*1000,"request":body})
            continue
        attempts.append({"attempt":n,"status":response.status_code,"response":response.json(),"ms":(perf_counter()-begin)*1000,"request":body})
        if response.status_code not in (200,201):
            if response.status_code in (502,503,504) and n==1:
                continue
            return None
        row = client.get("/bookings/"+response.json()["booking_id"],params={"run_id":str(run),"case_id":case})
        row.raise_for_status()
        return row.json()
    return None

def message_for(row):
    if not row:
        return "I could not confirm that appointment. Please check the booking details."
    local=datetime.fromisoformat(row["slot_iso"]).astimezone(ZoneInfo("Asia/Kolkata"))
    verb = "rescheduled" if row["last_action"]=="reschedule" else "booked"
    return f"Your appointment is {verb} for {local:%d %B %Y at %I:%M %p} India time."

def speak(text, path):
    if os.getenv("PIPER_MODEL"):
        import wave
        from piper import PiperVoice
        from functools import lru_cache
        if not hasattr(speak, "load_voice"):
            speak.load_voice = lru_cache(maxsize=1)(PiperVoice.load)
        voice=speak.load_voice(os.environ["PIPER_MODEL"])
        with wave.open(str(path), "wb") as output:
            voice.synthesize_wav(text, output)
        return
    import edge_tts
    asyncio.run(edge_tts.Communicate(text,os.getenv("TTS_VOICE","en-IN-NeerjaNeural")).save(str(path)))
