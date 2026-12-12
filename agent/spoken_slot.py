"""Ground date and time in the transcript for the appointment scheduler."""
from datetime import datetime, time, timedelta
import re

from .guards import INDIA, WEEKDAYS, caller_phone

ENGLISH_HOURS = "one two three four five six seven eight nine ten eleven twelve".split()
HINDI_HOURS = {
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पाँच": 5, "पांच": 5,
    "छह": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10, "ग्यारह": 11, "बारह": 12,
}
HOUR = r"(?<!\d)(1[0-2]|0?[1-9]|" + "|".join(ENGLISH_HOURS) + r")(?![\w])"
CORRECTION = re.compile(r"\b(?:actually|rather|instead)\b")
CANCEL_OR_NEGATE = re.compile(
    r"\b(?:unavailable|cannot|can't|do not|don't|not available|cancel|"
    r"hypothetically|what if)\b|(?:नहीं|मत करो|रद्द)"
)
BOOK = re.compile(r"\b(?:book|schedule|set up|arrange|make)\b|(?:बुक|तय कर)")
MOVE = re.compile(r"\b(?:move|reschedule|push back)\b|(?:बदल|रीशेड्यूल|रिशेड्यूल)")
ADDITIONAL = re.compile(r"\b(?:new|another|additional|second)\s+(?:appointment|booking|slot)\b|(?:नया|अलग|दूसरा)\s+(?:अपॉइंटमेंट|बुकिंग|स्लॉट)")
RELATIVE_DAY = re.compile(r"\b(day after tomorrow|tomorrow|today)\b|(?<!\S)(परसों|कल|आज)(?=\s|$)")


def spoken_day(text, reference):
    today = reference.date()
    dates = []
    relative = {"day after tomorrow": 2, "tomorrow": 1, "today": 0, "परसों": 2, "कल": 1, "आज": 0}
    for match in RELATIVE_DAY.finditer(text):
        dates.append(today + timedelta(days=relative[match.group()]))
    for index, day in enumerate(WEEKDAYS):
        if re.search(r"\b" + day + r"\b", text):
            distance = (index - today.weekday()) % 7
            if distance == 0:
                return None
            dates.append(today + timedelta(days=distance))
    distinct = set(dates)
    return distinct.pop() if len(distinct) == 1 else None


def hour_value(raw):
    return int(raw) if raw.isdecimal() else ENGLISH_HOURS.index(raw) + 1


def unique_clock(options):
    distinct = set(options)
    return distinct.pop() if len(distinct) == 1 else None


def within_business_hours(hour, minute):
    # The clinic offers slots between 09:00 and 18:00 India time.
    options = [time(hour % 12, minute), time(hour % 12 + 12, minute)]
    return unique_clock(value for value in options if time(9) <= value <= time(18))


def spoken_clock(text):
    explicit = []
    for match in re.finditer(HOUR + r"(?:(?:[:.]|\s+)([0-5]\d))?\s*([ap])\.?\s*m\.?(?!\w)", text):
        raw_hour, raw_minute, period = match.groups()
        hour = hour_value(raw_hour) % 12 + (12 if period == "p" else 0)
        explicit.append(time(hour, int(raw_minute or 0)))
    for match in re.finditer(
        r"(सुबह|दोपहर|शाम|रात)\s+([^\s]+)\s+बजे", text
    ):
        period, raw_hour = match.groups()
        hour = int(raw_hour) if raw_hour.isdecimal() else HINDI_HOURS.get(raw_hour)
        if hour is not None and 1 <= hour <= 12:
            explicit.append(time(hour % 12 + (0 if period == "सुबह" else 12)))
    half_hours = [hour_value(match.group(1)) for match in re.finditer(r"\bhalf past\s+" + HOUR, text)]
    if explicit and half_hours:
        return None
    if half_hours:
        return within_business_hours(half_hours[0], 30) if len(set(half_hours)) == 1 else None
    return unique_clock(explicit)


def resolve_spoken_booking(action, transcript, reference_time, session_phone, selected_booking):
    text = transcript.casefold()
    if CANCEL_OR_NEGATE.search(text):
        return None, None, "caller negated or qualified the request"

    if MOVE.search(text) and selected_booking:
        action = "reschedule"
    elif action != "book":
        return None, None, "no supported booking or explicit reschedule intent"
    elif selected_booking and not ADDITIONAL.search(text):
        return None, None, "selected appointment; clarification needed before creating an additional booking"

    if action == "book" and not BOOK.search(text):
        return None, None, "no explicit instruction to create a booking"

    phone, reason = caller_phone(text, session_phone)
    if not phone:
        return None, None, reason
    before, *corrections = CORRECTION.split(text)
    final = corrections[-1] if corrections else before
    reference = datetime.fromisoformat(reference_time).astimezone(INDIA)
    day = spoken_day(final, reference)
    if day is None and corrections and not RELATIVE_DAY.search(final) and not any(
        re.search(r"\b" + weekday + r"\b", final) for weekday in WEEKDAYS
    ):
        day = spoken_day(before, reference)
    clock = spoken_clock(final)
    if day is None or clock is None:
        return None, None, "date or time could not be resolved from the transcript"
    slot = datetime.combine(day, clock, INDIA)
    if slot <= reference:
        return None, None, "resolved slot has already passed"
    return action, {"phone_e164": phone, "slot_iso": slot.isoformat()}, "date and time grounded in transcript"
