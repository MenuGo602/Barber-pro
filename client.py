from datetime import datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import notify
from app.config import get_settings
from app.db import get_session
from app.deps import Principal, get_principal
from app.models import BOOKED, CANCELLED, Booking, Service
from app.schemas import BookingCreate, QueueJoin
from app.services import (booking_dict, check_client_limits, create_booking, find_next_slot,
                          queue_info, serialize)
from app.timeutil import now_local

router = APIRouter()
settings = get_settings()


@router.get("/me")
async def me(p: Principal = Depends(get_principal)):
    return {
        "name": p.client.name, "phone": p.client.phone,
        "is_owner": p.is_owner, "is_staff": p.is_staff,
        "barber_id": p.barber.id if p.barber else None,
    }


def _remember_phone(p: Principal, phone: str) -> None:
    if p.client.tg_id is not None:
        p.client.phone = phone


async def _respond(session: AsyncSession, booking: Booking, p: Principal, background: BackgroundTasks, now: datetime) -> dict:
    pos, wait = await queue_info(session, booking, now)
    info = booking_dict(booking, pos, wait)
    background.add_task(notify.booking_created, info, p.client.tg_id,
                        notify.staff_ids(booking.barber.tg_id))
    return info


@router.post("/bookings")
async def create(data: BookingCreate, background: BackgroundTasks,
                 p: Principal = Depends(get_principal), session: AsyncSession = Depends(get_session)):
    now = now_local()
    await check_client_limits(session, data.client_phone, now)
    start_at = datetime.combine(data.day, data.at)
    earliest = now + timedelta(minutes=settings.lead_min) if data.day == now.date() else None
    booking = await create_booking(
        session, barber_id=data.barber_id, service_id=data.service_id, start_at=start_at,
        client=p.client, client_name=data.client_name, client_phone=data.client_phone,
        source="app", earliest=earliest, now=now)
    _remember_phone(p, data.client_phone)
    await session.commit()
    return await _respond(session, booking, p, background, now)


@router.post("/queue/join")
async def join_queue(data: QueueJoin, background: BackgroundTasks,
                     p: Principal = Depends(get_principal), session: AsyncSession = Depends(get_session)):
    """«Hozir navbatga turish»: bugungi eng yaqin bo'sh vaqtga avtomatik yozadi."""
    now = now_local()
    await check_client_limits(session, data.client_phone, now)
    service = await session.get(Service, data.service_id)
    if service is None or not service.active:
        raise HTTPException(404, "Xizmat topilmadi")
    booking = None
    for _ in range(3):  # parallel so'rovlar to'qnashsa, qayta urinish
        nxt = await find_next_slot(session, service.duration_min, now, data.barber_id)
        if nxt is None:
            raise HTTPException(409, "Bugunga bo'sh vaqt qolmadi. Ertangi kunni tanlang")
        barber, start_at = nxt
        try:
            booking = await create_booking(
                session, barber_id=barber.id, service_id=service.id, start_at=start_at,
                client=p.client, client_name=data.client_name, client_phone=data.client_phone,
                source="queue", earliest=now, now=now)
            break
        except HTTPException as exc:
            if exc.status_code != 409:
                raise
    if booking is None:
        raise HTTPException(409, "Hozir band, bir ozdan keyin qayta urinib ko'ring")
    _remember_phone(p, data.client_phone)
    await session.commit()
    return await _respond(session, booking, p, background, now)


@router.get("/my/bookings")
async def my_bookings(p: Principal = Depends(get_principal), session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(
        select(Booking).where(Booking.client_id == p.client.id).order_by(Booking.start_at.desc()).limit(30)
    )).scalars().all()
    return await serialize(session, rows, now_local())


@router.post("/bookings/{booking_id}/cancel")
async def cancel(booking_id: int, background: BackgroundTasks,
                 p: Principal = Depends(get_principal), session: AsyncSession = Depends(get_session)):
    booking = await session.get(Booking, booking_id)
    if booking is None or booking.client_id != p.client.id:
        raise HTTPException(404, "Navbat topilmadi")
    if booking.status != BOOKED:
        raise HTTPException(409, "Bu navbatni endi bekor qilib bo'lmaydi")
    booking.status = CANCELLED
    await session.commit()
    info = booking_dict(booking)
    background.add_task(notify.cancelled_by_client, info, notify.staff_ids(booking.barber.tg_id))
    return info
