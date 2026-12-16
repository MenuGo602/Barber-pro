from datetime import date, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import notify
from app.db import get_session
from app.deps import Principal, require_owner, require_staff
from app.models import (ARRIVED, BOOKED, CANCELLED, DONE, IN_PROGRESS, NO_SHOW,
                        Barber, Booking, Client, Service)
from app.schemas import StatusIn, WalkinIn
from app.services import (booking_dict, create_booking, day_bounds, find_next_slot, serialize)
from app.timeutil import now_local

router = APIRouter(prefix="/staff")

# yangi holat -> qaysi holatlardan o'tish mumkin
TRANSITIONS = {
    ARRIVED: {BOOKED},
    IN_PROGRESS: {BOOKED, ARRIVED},
    DONE: {IN_PROGRESS},
    NO_SHOW: {BOOKED, ARRIVED},
    CANCELLED: {BOOKED, ARRIVED},
}


def _check_barber_access(p: Principal, barber_id: int) -> None:
    if not p.is_owner and (p.barber is None or p.barber.id != barber_id):
        raise HTTPException(403, "Bu usta navbatlariga ruxsat yo'q")


@router.get("/queue")
async def staff_queue(day: date | None = None, barber_id: int | None = None,
                      p: Principal = Depends(require_staff), session: AsyncSession = Depends(get_session)):
    now = now_local()
    lo, hi = day_bounds(day or now.date())
    stmt = select(Booking).where(Booking.start_at >= lo, Booking.start_at < hi,
                                 Booking.status != CANCELLED).order_by(Booking.start_at)
    if not p.is_owner:
        stmt = stmt.where(Booking.barber_id == p.barber.id)
    elif barber_id is not None:
        stmt = stmt.where(Booking.barber_id == barber_id)
    rows = (await session.execute(stmt)).scalars().all()
    return await serialize(session, rows, now)


async def _notify_next(session: AsyncSession, b: Booking, background: BackgroundTasks) -> None:
    """Usta navbatni boshlaganda/tugatganda keyingi mijozga «navbatingiz keldi» xabari."""
    _, hi = day_bounds(b.start_at.date())
    row = (await session.execute(
        select(Booking, Client.tg_id).join(Client, Client.id == Booking.client_id).where(
            Booking.barber_id == b.barber_id, Booking.id != b.id,
            Booking.status.in_((BOOKED, ARRIVED)), Booking.notified_next.is_(False),
            Booking.start_at > b.start_at, Booking.start_at < hi).order_by(Booking.start_at).limit(1)
    )).first()
    if row is None:
        return
    nxt, tg_id = row
    if tg_id:
        nxt.notified_next = True
        await session.commit()
        background.add_task(notify.you_are_next, booking_dict(nxt), tg_id)


@router.post("/bookings/{booking_id}/status")
async def set_status(booking_id: int, data: StatusIn, background: BackgroundTasks,
                     p: Principal = Depends(require_staff), session: AsyncSession = Depends(get_session)):
    b = await session.get(Booking, booking_id)
    if b is None:
        raise HTTPException(404, "Navbat topilmadi")
    _check_barber_access(p, b.barber_id)
    if b.status not in TRANSITIONS[data.status]:
        raise HTTPException(409, "Bu holatga o'tish mumkin emas")
    b.status = data.status
    await session.commit()

    info = booking_dict(b)
    if data.status == CANCELLED and b.client_id:
        client = await session.get(Client, b.client_id)
        if client and client.tg_id:
            background.add_task(notify.cancelled_by_staff, info, client.tg_id)
    if data.status in (IN_PROGRESS, DONE, NO_SHOW, CANCELLED):
        await _notify_next(session, b, background)
    return info


@router.post("/walkin")
async def walkin(data: WalkinIn, p: Principal = Depends(require_staff),
                 session: AsyncSession = Depends(get_session)):
    """Telefon orqali yoki do'konga kelgan mijozni qo'lda qo'shish."""
    _check_barber_access(p, data.barber_id)
    now = now_local()
    service = await session.get(Service, data.service_id)
    if service is None or not service.active:
        raise HTTPException(404, "Xizmat topilmadi")
    if data.at is not None:
        start_at = datetime.combine(now.date(), data.at)
    else:
        nxt = await find_next_slot(session, service.duration_min, now, data.barber_id)
        if nxt is None:
            raise HTTPException(409, "Bugunga bo'sh vaqt qolmadi")
        start_at = nxt[1]
    booking = await create_booking(
        session, barber_id=data.barber_id, service_id=data.service_id, start_at=start_at,
        client=None, client_name=data.client_name, client_phone=data.client_phone,
        source="walkin", status=ARRIVED, enforce_hours=False, now=now)
    await session.commit()
    return booking_dict(booking)


@router.get("/schedule")
async def schedule(day: date | None = None, p: Principal = Depends(require_owner),
                   session: AsyncSession = Depends(get_session)):
    now = now_local()
    lo, hi = day_bounds(day or now.date())
    barbers = (await session.execute(select(Barber).where(Barber.active.is_(True)).order_by(Barber.id))).scalars().all()
    rows = (await session.execute(
        select(Booking).where(Booking.start_at >= lo, Booking.start_at < hi, Booking.status != CANCELLED)
        .order_by(Booking.start_at)
    )).scalars().all()
    items = await serialize(session, rows, now)
    return [{"barber_id": b.id, "barber_name": b.name,
             "bookings": [i for i in items if i["barber_id"] == b.id]} for b in barbers]
