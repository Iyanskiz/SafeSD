"""time and date text in english and spanish. spanish times carry their own article ("las 4 p. m.")."""
from datetime import datetime

from app.config import TZ

DAYS = {"en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "es": ["lun.", "mar.", "mié.", "jue.", "vie.", "sáb.", "dom."]}
MONTHS = {"en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
          "es": ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]}


def time_text(dt: datetime, lang: str = "en") -> str:
    t = dt.astimezone(TZ)
    h = t.hour % 12 or 12
    hm = f"{h}" if t.minute == 0 else f"{h}:{t.minute:02d}"
    if lang == "es":
        return f"{'la' if h == 1 else 'las'} {hm} {'a. m.' if t.hour < 12 else 'p. m.'}"
    return f"{hm} {'AM' if t.hour < 12 else 'PM'}"


def date_text(dt: datetime, lang: str = "en") -> str:
    t = dt.astimezone(TZ)
    if lang == "es":
        return f"{t.day} {MONTHS['es'][t.month - 1]}"
    return f"{MONTHS['en'][t.month - 1]} {t.day}"


def when_text(dt: datetime, now: datetime, lang: str = "en") -> str:
    """'8 PM' today, otherwise 'Sat 8 PM'"""
    t, n = dt.astimezone(TZ), now.astimezone(TZ)
    if t.date() == n.date():
        return time_text(dt, lang)
    day = DAYS[lang][t.weekday()]
    return f"el {day} a {time_text(dt, lang)}" if lang == "es" else f"{day} {time_text(dt, lang)}"


def span_text(starts: datetime | None, ends: datetime | None, now: datetime, lang: str = "en") -> str:
    """' until 8 PM', or ' from Sat 4 PM until Mon noon' when it hasn't started yet. leading space on purpose"""
    out = ""
    if starts and starts > now:
        out += f" desde {when_text(starts, now, lang)}" if lang == "es" else f" from {when_text(starts, now, lang)}"
    if ends:
        out += f" hasta {when_text(ends, now, lang)}" if lang == "es" else f" until {when_text(ends, now, lang)}"
    return out


def when_updated(dt: datetime, lang: str = "en") -> str:
    """'updated Dec 11, 11 AM' style stamp for source lines"""
    return f"{date_text(dt, lang)}, {time_text(dt, lang)}"
