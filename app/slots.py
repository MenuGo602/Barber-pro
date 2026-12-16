"""Bo'sh vaqtlarni hisoblash (toza funksiyalar, bazasiz, test qilish oson)."""
from datetime import date, datetime, time, timedelta

Interval = tuple[datetime, datetime]


def overlaps(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    """Yarim ochiq oraliqlar: bir oraliq tugagan paytda ikkinchisi boshlansa, to'qnashuv emas."""
    return a_start < b_end and b_start < a_end


def generate_slots(
    day: date,
    work_start: time,
    work_end: time,
    duration_min: int,
    busy: list[Interval],
    step_min: int,
    earliest: datetime | None = None,
) -> list[datetime]:
    if duration_min <= 0 or step_min <= 0:
        return []
    start = datetime.combine(day, work_start)
    end = datetime.combine(day, work_end)
    if end <= start:
        return []
    duration = timedelta(minutes=duration_min)
    step = timedelta(minutes=step_min)
    slots: list[datetime] = []
    t = start
    while t + duration <= end:
        if (earliest is None or t >= earliest) and not any(
            overlaps(t, t + duration, b_start, b_end) for b_start, b_end in busy
        ):
            slots.append(t)
        t += step
    return slots
