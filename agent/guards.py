"""Ground a proposed tool call in caller evidence before making a write."""
import re
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

INDIA = ZoneInfo("Asia/Kolkata")
WEEKDAYS = ["monday","tuesday","wednesday","thursday","friday","saturday","sunday"]

def resolve_day(text, reference):
    today = datetime.fromisoformat(reference).astimezone(INDIA).date()
    if re.search(r"\bday after tomorrow\b|परसों",text):
        return today + timedelta(days=2)
    if re.search(r"\btomorrow\b|कल",text):
        return today + timedelta(days=1)
    if re.search(r"\btoday\b|आज",text):
        return today
    found = [i for i,w in enumerate(WEEKDAYS) if re.search(r"\b"+w+r"\b",text)]
    if len(found) == 1:
        distance = (found[0] - today.weekday()) % 7
        # Same weekday is ambiguous between today and next week.
        return today + timedelta(days=distance) if distance else None
    return None

def clock_time(text):
    # Match explicit AM/PM only. Multiple times need a clear correction marker.
    tail = re.split(r"\b(?:actually|rather|instead)\b",text)[-1]
    hits = re.findall(r"(?<!\d)(1[0-2]|0?[1-9])(?::([0-5]\d))?\s*([ap])\.?\s*m\.?(?!\w)",tail)
    if len(hits)==1:
        hour,minute,period=hits[0]
        return time(int(hour)%12 + (12 if period=="p" else 0),int(minute or 0))
    return None

def caller_phone(text, session_phone):
    numbers = re.findall(r"(?<!\d)(?:\+?91[ -]?)?([6-9](?:[ -]?\d){9})(?!\d)", text)
    distinct = {"+91" + re.sub(r"\D", "", number) for number in numbers}
    if len(distinct) > 1:
        return None, "multiple possible callback numbers"
    phone = next(iter(distinct), None) or session_phone
    if not phone:
        return None, "no complete callback number in the transcript or caller context"
    return phone, None


def grounded_args(args, transcript, reference, session_phone):
    text = transcript.casefold()
    if re.search(r"\b(unavailable|do not book|don't book|cannot attend)\b", text):
        return None, "caller stated unavailability"
    phone, reason = caller_phone(text, session_phone)
    if not phone:
        return None, reason
    supplied=args.get("slot_iso")
    if not isinstance(supplied,str):
        return None,"missing proposed date and time"
    day=resolve_day(text,reference)
    clock=clock_time(text)
    if day is not None and clock is not None:
        slot=datetime.combine(day,clock,INDIA)
    else:
        try:
            slot=datetime.fromisoformat(supplied)
        except ValueError:
            return None,"malformed timestamp without sufficient spoken evidence to reconstruct it"
        if slot.tzinfo is None:
            return None,"timestamp lacks UTC offset"
        slot=slot.astimezone(INDIA)
        if day is not None:
            slot=datetime.combine(day,slot.time(),INDIA)
        if clock is not None:
            slot=datetime.combine(slot.date(),clock,INDIA)
    return {"phone_e164":phone,"slot_iso":slot.isoformat()},"validated against caller evidence"

def allows_new_booking(action, selected_booking, transcript):
    """A caller in an existing booking's context must explicitly request an additional slot."""
    if action != "book" or not selected_booking:
        return True
    return bool(re.search(r"\b(?:new|another|additional|second)\s+(?:appointment|booking|slot)\b|(?:नया|अलग|दूसरा)\s+(?:अपॉइंटमेंट|बुकिंग|स्लॉट)",transcript.casefold()))
