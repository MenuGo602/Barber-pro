from datetime import time

from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import Barber, Service


async def seed_demo() -> None:
    """SEED_DEMO=true bo'lsa va jadvallar bo'sh bo'lsa, demo ma'lumot qo'shadi."""
    async with SessionLocal() as session:
        if not await session.scalar(select(func.count()).select_from(Barber)):
            session.add_all([
                Barber(name="Bobur", role="Fade, klassik", work_start=time(9, 0), work_end=time(20, 0)),
                Barber(name="Jasur", role="Soqol, styling", work_start=time(9, 0), work_end=time(20, 0)),
                Barber(name="Dilshod", role="Bolalar soch", work_start=time(10, 0), work_end=time(21, 0)),
            ])
        if not await session.scalar(select(func.count()).select_from(Service)):
            session.add_all([
                Service(name="Soch olish", duration_min=45, price_uzs=70000),
                Service(name="Soqol", duration_min=30, price_uzs=40000),
                Service(name="Soch + soqol", duration_min=70, price_uzs=100000),
            ])
        await session.commit()
