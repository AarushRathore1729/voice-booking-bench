"""Use a conservative grammar for explicit requests and retain model fallback."""
import re
from .spoken_slot import resolve_spoken_booking

COMMAND = re.compile(
    r"^(?:(?:can|could|would) you )?(?:please )?"
    r"(?P<verb>book|schedule|make|move|reschedule)\b"
)
AMBIGUOUS = re.compile(
    r"\b(?:or|either|unless|maybe|might|if|not|never|except|available|between|until|"
    r"actually|rather|instead|after lunch|before|change|cancel|check|confirm|"
    r"around|approximately|about|possibly|any|earlier|later|next|last|every)\b"
    r"|\b(?:and|then)\b|\d{5,}"
)
CLOCK = re.compile(
    r"\b(1[0-2]|0?[1-9]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
    r"(?:(?:[:.]|\s+)([0-5]\d|fifteen|thirty|forty five))?\s*"
    r"(?:in the (morning|afternoon|evening)|([ap])\.?\s*m\.?)(?!\w)"
)
MINUTES = {"fifteen": "15", "thirty": "30", "forty five": "45"}


def normalized_time(text):
    def replace(match):
        hour, minutes, period, meridiem = match.groups()
        if period:
            meridiem = "a" if period == "morning" else "p"
        minute = MINUTES.get(minutes, minutes) or "00"
        return f"{hour}:{minute} {meridiem}m"

    text = re.sub(r"\bnoon\b", "12:00 pm", text.casefold())
    return CLOCK.sub(replace, text)


def direct_request(transcript, reference, session_phone, selected):
    """Return a proposed tool call only for a single, explicit, verified request."""
    text = " ".join(transcript.casefold().split())
    command = COMMAND.match(text)
    if not command or not session_phone or AMBIGUOUS.search(text):
        return None
    if not re.search(r"\b(?:appointment|slot|meeting|booking)\b", text):
        return None
    if re.search(r"\b(?:phone|number|call me|contact|mobile)\b", text):
        return None
    move = command["verb"] in {"move", "reschedule"}
    if move != bool(selected):
        return None
    action = "reschedule" if move else "book"
    name, args, _ = resolve_spoken_booking(
        action, normalized_time(text), reference, session_phone, selected
    )
    if not args or name != action or args["phone_e164"] != session_phone:
        return None
    return {"function": {"name": name, "arguments": args}}
