from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.deps import Principal, require_owner
from app.models import Barber, Service
from app.schemas import BarberIn, BarberPatch, ServiceIn, ServicePatch
from app.services import barber_dict, service_dict
from app.utils import parse_hours

router = APIRouter(prefix="/owner")


@router.get("/barbers")
async def list_barbers(p: Principal = Depends(require_owner), session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(select(Barber).order_by(Barber.id))).scalars().all()
    return [barber_dict(b) for b in rows]


@router.post("/barbers")
async def add_barber(data: BarberIn, p: Principal = Depends(require_owner),
                     session: AsyncSession = Depends(get_session)):
    start, end = parse_hours(data.work_hours)
    barber = Barber(name=data.name, role=data.role, work_start=start, work_end=end,
                    tg_id=data.tg_id, active=data.active)
    session.add(barber)
    await session.commit()
    return barber_dict(barber)


@router.patch("/barbers/{barber_id}")
async def edit_barber(barber_id: int, data: BarberPatch, p: Principal = Depends(require_owner),
                      session: AsyncSession = Depends(get_session)):
    barber = await session.get(Barber, barber_id)
    if barber is None:
        raise HTTPException(404, "Usta topilmadi")
    fields = data.model_dump(exclude_unset=True)
    if "work_hours" in fields:
        hours = fields.pop("work_hours")
        if hours is not None:
            barber.work_start, barber.work_end = parse_hours(hours)
    for key, value in fields.items():
        if value is None and key != "tg_id":
            continue
        setattr(barber, key, value)
    await session.commit()
    return barber_dict(barber)


@router.get("/services")
async def list_services(p: Principal = Depends(require_owner), session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(select(Service).order_by(Service.id))).scalars().all()
    return [service_dict(s) for s in rows]


@router.post("/services")
async def add_service(data: ServiceIn, p: Principal = Depends(require_owner),
                      session: AsyncSession = Depends(get_session)):
    service = Service(**data.model_dump())
    session.add(service)
    await session.commit()
    return service_dict(service)


@router.patch("/services/{service_id}")
async def edit_service(service_id: int, data: ServicePatch, p: Principal = Depends(require_owner),
                       session: AsyncSession = Depends(get_session)):
    service = await session.get(Service, service_id)
    if service is None:
        raise HTTPException(404, "Xizmat topilmadi")
    for key, value in data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(service, key, value)
    await session.commit()
    return service_dict(service)
