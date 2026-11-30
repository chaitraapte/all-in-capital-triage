"""Scheduling for an 'advance to call' recommendation. Produces a
downloadable .ics file and a draft outreach email shown in the UI for a
human to send themselves. Deliberately does NOT send any email or create any
real calendar event -- that would need a connected mailbox/calendar and
explicit per-message user approval, which is out of scope here and, per this
session's own action-category rules, not something that can be automated
silently regardless."""
import uuid
from datetime import datetime, timedelta, time


def next_call_slot(now=None):
    """Tuesday or Thursday afternoon, 30 minutes -- per partner meeting
    notes ('Tuesday or Thursday afternoons, 30 minutes')."""
    now = now or datetime.now()
    for add_days in range(1, 8):
        candidate = now + timedelta(days=add_days)
        if candidate.weekday() in (1, 3):  # Tue=1, Thu=3
            return datetime.combine(candidate.date(), time(hour=15, minute=0))
    return now + timedelta(days=1)


def build_ics(company, slot_dt, is_deeptech):
    uid = f"{uuid.uuid4()}@all-in-capital-triage"
    dtstart = slot_dt.strftime("%Y%m%dT%H%M%S")
    dtend = (slot_dt + timedelta(minutes=30)).strftime("%Y%m%dT%H%M%S")
    attendee_note = "Aditya joins for deeptech calls, per partner notes." if is_deeptech else ""
    description = f"First screening call with {company}. {attendee_note}".strip()
    return (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//All In Capital Triage//EN\r\n"
        "BEGIN:VEVENT\r\n"
        f"UID:{uid}\r\n"
        f"DTSTAMP:{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}\r\n"
        f"DTSTART:{dtstart}\r\n"
        f"DTEND:{dtend}\r\n"
        f"SUMMARY:All In Capital <> {company} -- screening call\r\n"
        f"DESCRIPTION:{description}\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )


def draft_email(company, founder_name, slot_dt):
    subject = f"All In Capital <> {company} -- quick call?"
    body = (
        f"Hi {founder_name or 'there'},\n\n"
        f"Thanks for applying to All In Capital. We'd like to set up a short call -- "
        f"would {slot_dt.strftime('%A %d %B, %I:%M %p')} (30 minutes) work for you? "
        "Calendar invite attached.\n\nBest,\nRiya"
    )
    return {"subject": subject, "body": body, "note": "Draft only -- not sent. Review and send yourself."}
