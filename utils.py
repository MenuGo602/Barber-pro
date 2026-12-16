"""Kichik toza funksiyalar (telefon, ish vaqti)."""
import re
from datetime import time

_PHONE_RE = re.compile(r"^\+?\d{9,15}$")
_HOURS_RE = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*[-–—]\s*(\d{1,2}):(\d{2})\s*$")


def normalize_phone(raw: str) -> str:
    s = re.sub(r"[\s\-()]", "", raw or "")
    if not _PHONE_RE.match(s):
        raise ValueError("Telefon raqam noto'g'ri. Masalan: +998901234567")
    if s.startswith("+"):
        return s
    if len(s) == 9:
        return "+998" + s
    return "+" + s


def parse_hours(value: str) -> tuple[time, time]:
    m = _HOURS_RE.match(value or "")
    if not m:
        raise ValueError("Ish vaqti formati: 09:00 - 20:00")
    h1, m1, h2, m2 = (int(x) for x in m.groups())
    try:
        start, end = time(h1, m1), time(h2, m2)
    except ValueError:
        raise ValueError("Ish vaqti formati: 09:00 - 20:00") from None
    if end <= start:
        raise ValueError("Tugash vaqti boshlanishidan keyin bo'lishi kerak")
    return start, end


def fmt_hours(start: time, end: time) -> str:
    return f"{start:%H:%M} - {end:%H:%M}"
