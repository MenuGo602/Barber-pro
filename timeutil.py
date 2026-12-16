"""Vaqt yordamchilari. Bazada barcha vaqtlar do'kon vaqtida (naive) saqlanadi."""
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo

from app.config import get_settings

MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun",
          "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"]


@lru_cache
def _tz():
    try:
        return ZoneInfo(get_settings().timezone)
    except Exception:  # tzdata yo'q bo'lsa, O'zbekiston UTC+5 (yozgi vaqt yo'q)
        return timezone(timedelta(hours=5))


def now_local() -> datetime:
    return datetime.now(_tz()).replace(tzinfo=None)


def fmt_dt(dt: datetime) -> str:
    return f"{dt.day}-{MONTHS[dt.month - 1]}, {dt:%H:%M}"


def fmt_price(value: int) -> str:
    return f"{value:,}".replace(",", " ")
