"""Autentifikatsiya: Telegram initData, veb-token (SMS'siz) va dev rejimi."""
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_session
from app.models import Barber, Client
from app.security import read_web_token, validate_init_data

settings = get_settings()


@dataclass
class Principal:
    client: Client
    tg_id: int | None
    is_owner: bool
    barber: Barber | None

    @property
    def is_staff(self) -> bool:
        return self.is_owner or self.barber is not None


async def _tg_client(session: AsyncSession, tg_id: int, name: str) -> Client:
    stmt = select(Client).where(Client.tg_id == tg_id)
    client = (await session.execute(stmt)).scalar_one_or_none()
    if client is None:
        client = Client(tg_id=tg_id, name=name)
        session.add(client)
        try:
            await session.commit()
        except IntegrityError:  # parallel so'rovlar bir vaqtda yaratishga urindi
            await session.rollback()
            client = (await session.execute(stmt)).scalar_one()
    elif name and client.name != name:
        client.name = name
        await session.commit()
    return client


async def get_principal(
    authorization: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
) -> Principal:
    if not authorization:
        raise HTTPException(401, "Kirish talab qilinadi")
    scheme, _, value = authorization.partition(" ")
    scheme = scheme.lower()
    tg_id: int | None = None
    client: Client | None = None

    if scheme == "tma":
        user = validate_init_data(value, settings.bot_token)
        if not user:
            raise HTTPException(401, "Telegram ma'lumoti yaroqsiz")
        tg_id = int(user["id"])
        name = " ".join(x for x in (user.get("first_name"), user.get("last_name")) if x)[:100]
        client = await _tg_client(session, tg_id, name or "Mijoz")
    elif scheme == "web":
        client_id = read_web_token(value, settings.secret_key)
        client = await session.get(Client, client_id) if client_id else None
        if client is None:
            raise HTTPException(401, "Seans tugagan, qayta kiring")
    elif scheme == "dev" and settings.dev_mode:
        raw_id, _, name = value.partition(":")
        try:
            tg_id = int(raw_id)
        except ValueError:
            raise HTTPException(401, "dev id noto'g'ri") from None
        client = await _tg_client(session, tg_id, name or "Dev")
    else:
        raise HTTPException(401, "Kirish talab qilinadi")

    barber = None
    if tg_id is not None:
        barber = (await session.execute(
            select(Barber).where(Barber.tg_id == tg_id, Barber.active.is_(True))
        )).scalars().first()
    return Principal(client=client, tg_id=tg_id, is_owner=tg_id in settings.owner_ids if tg_id is not None else False,
                     barber=barber)


async def require_staff(p: Principal = Depends(get_principal)) -> Principal:
    if not p.is_staff:
        raise HTTPException(403, "Faqat xodimlar uchun")
    return p


async def require_owner(p: Principal = Depends(get_principal)) -> Principal:
    if not p.is_owner:
        raise HTTPException(403, "Faqat ega uchun")
    return p
