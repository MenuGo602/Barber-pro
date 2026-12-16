"""Eslatmalar: navbatdan 1 kun va 1 soat oldin Telegramga xabar."""
import asyncio
import logging
from datetime import timedelta

from sqlalchemy import select

from app import notify
from app.db import SessionLocal
from app.models import BOOKED, Booking, Client
from app.services import booking_dict
from app.timeutil import now_local

log = logging.getLogger(__name__)


async def run_once() -> None:
    now = now_local()
    async with SessionLocal() as session:
        rows = (await session.execute(
            select(Booking, Client.tg_id)
            .join(Client, Client.id == Booking.client_id)
            .where(Booking.status == BOOKED, Booking.start_at > now,
                   Booking.start_at <= now + timedelta(hours=24),
                   (Booking.reminded_day.is_(False)) | (Booking.reminded_hour.is_(False)))
        )).all()
        for booking, tg_id in rows:
            left = booking.start_at - now
            info = booking_dict(booking)
            if left <= timedelta(hours=1) and not booking.reminded_hour:
                booking.reminded_hour = True
                booking.reminded_day = True
                await notify.reminder(info, tg_id, "hour")
            elif not booking.reminded_day and left > timedelta(hours=2):
                booking.reminded_day = True
                await notify.reminder(info, tg_id, "day")
        await session.commit()


async def reminder_loop() -> None:
    while True:
        try:
            await run_once()
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Eslatmalar sikli xatosi")
        await asyncio.sleep(60)
