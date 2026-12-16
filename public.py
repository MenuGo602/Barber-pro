from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_session
from app.models import Barber, Client, Service
from app.schemas import WebLogin
from app.security import make_web_token
from app.services import free_slots, queue_summary, service_dict
from app.timeutil import now_local
from app.utils import fmt_hours

router = APIRouter()
settings = get_settings()


@router.get("/shop")
async def shop():
    return {
        "name": settings.shop_name,
        "address": settings.shop_address,
        "public_url": settings.public_url,
        "telegram_url": f"https://t.me/{settings.bot_username}" if settings.bot_username else None,
        "max_days_ahead": settings.max_days_ahead,
        "today": now_local().date().isoformat(),
    }


@router.get("/barbers")
async def barbers(session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(select(Barber).where(Barber.active.is_(True)).order_by(Barber.id))).scalars().all()
    return [{"id": b.id, "name": b.name, "role": b.role, "work_hours": fmt_hours(b.work_start, b.work_end)} for b in rows]


@router.get("/services")
async def services(session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(select(Service).where(Service.active.is_(True)).order_by(Service.id))).scalars().all()
    return [service_dict(s) for s in rows]


@router.get("/slots")
async def slots(barber_id: int, service_id: int, day: date, session: AsyncSession = Depends(get_session)):
    barber = await session.get(Barber, barber_id)
    service = await session.get(Service, service_id)
    if barber is None or not barber.active or service is None or not service.active:
        raise HTTPException(404, "Usta yoki xizmat topilmadi")
    times = await free_slots(session, barber, service, day, now_local())
    return {"slots": [t.strftime("%H:%M") for t in times]}


@router.get("/queue/summary")
async def summary(session: AsyncSession = Depends(get_session)):
    return await queue_summary(session, now_local())


@router.post("/auth/web")
async def auth_web(data: WebLogin, session: AsyncSession = Depends(get_session)):
    """Telegramsiz kirish: SMS yo'q. Har bir kirish brauzerga alohida mijoz yozuvi va token beradi."""
    client = Client(name=data.name, phone=data.phone)
    session.add(client)
    await session.commit()
    return {"token": make_web_token(client.id, settings.secret_key)}
