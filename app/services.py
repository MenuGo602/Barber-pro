"""Biznes mantiq: bo'sh vaqtlar, bron yaratish, navbat o'rni."""
import math
from datetime import date, datetime, time, timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import ACTIVE_STATUSES, BOOKED, NO_SHOW, Barber, Booking, Client, Service
from app.slots import generate_slots, overlaps
from app.timeutil import now_local
from app.utils import fmt_hours

settings = get_settings()


def day_bounds(day: date) -> tuple[datetime, datetime]:
    lo = datetime.combine(day, time.min)
    return lo, lo + timedelta(days=1)


async def day_busy(session: AsyncSession, barber_id: int, day: date) -> list[tuple[datetime, datetime]]:
    lo, hi = day_bounds(day)
    rows = await session.execute(
        select(Booking.start_at, Booking.end_at).where(
            Booking.barber_id == barber_id,
            Booking.status.in_(ACTIVE_STATUSES),
            Booking.start_at >= lo,
            Booking.start_at < hi,
        )
    )
    return [(r[0], r[1]) for r in rows.all()]


def _earliest_for(day: date, now: datetime) -> datetime | None:
    return now + timedelta(minutes=settings.lead_min) if day == now.date() else None


async def free_slots(session: AsyncSession, barber: Barber, service: Service, day: date, now: datetime) -> list[datetime]:
    today = now.date()
    if day < today or day > today + timedelta(days=settings.max_days_ahead):
        return []
    busy = await day_busy(session, barber.id, day)
    return generate_slots(day, barber.work_start, barber.work_end, service.duration_min,
                          busy, settings.slot_step_min, _earliest_for(day, now))


async def find_next_slot(session: AsyncSession, duration_min: int, now: datetime,
                         barber_id: int | None = None) -> tuple[Barber, datetime] | None:
    """Bugun uchun eng yaqin bo'sh vaqt (barcha ustalar yoki bitta usta bo'yicha)."""
    stmt = select(Barber).where(Barber.active.is_(True)).order_by(Barber.id)
    if barber_id is not None:
        stmt = stmt.where(Barber.id == barber_id)
    barbers = (await session.execute(stmt)).scalars().all()
    best: tuple[Barber, datetime] | None = None
    for barber in barbers:
        busy = await day_busy(session, barber.id, now.date())
        slots = generate_slots(now.date(), barber.work_start, barber.work_end, duration_min,
                               busy, settings.slot_step_min, now)
        if slots and (best is None or slots[0] < best[1]):
            best = (barber, slots[0])
    return best


async def check_client_limits(session: AsyncSession, phone: str, now: datetime) -> None:
    """Soxta/takroriy bronlardan himoya (SMS-tasdiqsiz ishlaganimiz uchun)."""
    active = await session.scalar(
        select(func.count()).select_from(Booking).where(
            Booking.client_phone == phone, Booking.status == BOOKED, Booking.end_at > now)
    ) or 0
    if active >= settings.max_active_per_phone:
        raise HTTPException(409, f"Bitta raqamdan {settings.max_active_per_phone} tadan ortiq faol navbat bo'lmaydi")
    no_shows = await session.scalar(
        select(func.count()).select_from(Booking).where(
            Booking.client_phone == phone, Booking.status == NO_SHOW,
            Booking.start_at > now - timedelta(days=30))
    ) or 0
    if no_shows >= settings.no_show_limit:
        raise HTTPException(403, "Iltimos, navbat olish uchun barbershopga qo'ng'iroq qiling")


async def create_booking(
    session: AsyncSession, *, barber_id: int, service_id: int, start_at: datetime,
    client: Client | None, client_name: str, client_phone: str | None,
    source: str, status: str = BOOKED, enforce_hours: bool = True,
    earliest: datetime | None = None, now: datetime | None = None,
) -> Booking:
    """Usta qatorini qulflab (FOR UPDATE), band emasligini qayta tekshirib yozadi: ikki kishi bir vaqtni ola olmaydi."""
    now = now or now_local()
    barber = (await session.execute(
        select(Barber).where(Barber.id == barber_id, Barber.active.is_(True)).with_for_update()
    )).scalar_one_or_none()
    service = await session.get(Service, service_id)
    if barber is None:
        raise HTTPException(404, "Usta topilmadi")
    if service is None or not service.active:
        raise HTTPException(404, "Xizmat topilmadi")

    end_at = start_at + timedelta(minutes=service.duration_min)
    busy = await day_busy(session, barber.id, start_at.date())
    if enforce_hours:
        slots = generate_slots(start_at.date(), barber.work_start, barber.work_end,
                               service.duration_min, busy, settings.slot_step_min, earliest)
        ok = start_at in slots
    else:
        ok = not any(overlaps(start_at, end_at, b0, b1) for b0, b1 in busy)
    if not ok:
        raise HTTPException(409, "Bu vaqt band bo'lib qoldi. Boshqa vaqtni tanlang")

    delta = start_at - now
    booking = Booking(
        client_id=client.id if client else None,
        client_name=client_name, client_phone=client_phone,
        barber=barber, service=service,
        start_at=start_at, end_at=end_at, status=status, source=source,
        reminded_hour=delta < timedelta(minutes=70),
        reminded_day=delta < timedelta(hours=25),
    )
    session.add(booking)
    await session.flush()
    return booking


async def queue_info(session: AsyncSession, b: Booking, now: datetime) -> tuple[int | None, int | None]:
    """Bugungi faol navbat uchun: nechanchi o'rinda va taxminan necha daqiqa qoldi."""
    if b.status not in ACTIVE_STATUSES or b.start_at.date() != now.date():
        return None, None
    lo, _ = day_bounds(now.date())
    ahead = await session.scalar(
        select(func.count()).select_from(Booking).where(
            Booking.barber_id == b.barber_id, Booking.id != b.id,
            Booking.status.in_(ACTIVE_STATUSES),
            Booking.start_at >= lo, Booking.start_at < b.start_at, Booking.end_at > now)
    ) or 0
    wait = max(0, math.ceil((b.start_at - now).total_seconds() / 60))
    return ahead + 1, wait


def booking_dict(b: Booking, position: int | None = None, wait_min: int | None = None) -> dict:
    return {
        "id": b.id,
        "barber_id": b.barber_id, "barber_name": b.barber.name,
        "service_id": b.service_id, "service_name": b.service.name,
        "price_uzs": b.service.price_uzs, "duration_min": b.service.duration_min,
        "client_name": b.client_name, "client_phone": b.client_phone,
        "start_at": b.start_at.isoformat(timespec="minutes"),
        "day": b.start_at.date().isoformat(),
        "time": b.start_at.strftime("%H:%M"), "end_time": b.end_at.strftime("%H:%M"),
        "status": b.status, "source": b.source,
        "position": position, "wait_min": wait_min,
    }


async def serialize(session: AsyncSession, bookings, now: datetime) -> list[dict]:
    out = []
    for b in bookings:
        pos, wait = await queue_info(session, b, now)
        out.append(booking_dict(b, pos, wait))
    return out


async def queue_summary(session: AsyncSession, now: datetime) -> dict:
    lo, hi = day_bounds(now.date())
    in_queue = await session.scalar(
        select(func.count()).select_from(Booking).where(
            Booking.status.in_(ACTIVE_STATUSES), Booking.start_at >= lo,
            Booking.start_at < hi, Booking.end_at > now)
    ) or 0
    shortest = await session.scalar(select(func.min(Service.duration_min)).where(Service.active.is_(True)))
    nxt = await find_next_slot(session, shortest, now) if shortest else None
    return {
        "in_queue": in_queue,
        "next_free_time": nxt[1].strftime("%H:%M") if nxt else None,
        "next_free_in_min": max(0, math.ceil((nxt[1] - now).total_seconds() / 60)) if nxt else None,
    }


def barber_dict(b: Barber) -> dict:
    return {"id": b.id, "name": b.name, "role": b.role,
            "work_hours": fmt_hours(b.work_start, b.work_end), "tg_id": b.tg_id, "active": b.active}


def service_dict(s: Service) -> dict:
    return {"id": s.id, "name": s.name, "duration_min": s.duration_min,
            "price_uzs": s.price_uzs, "active": s.active}
