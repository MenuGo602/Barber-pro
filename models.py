from datetime import datetime, time

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.timeutil import now_local

# Navbat holatlari
BOOKED = "booked"            # band qilingan
ARRIVED = "arrived"          # mijoz keldi (kutmoqda)
IN_PROGRESS = "in_progress"  # kesilmoqda
DONE = "done"
NO_SHOW = "no_show"
CANCELLED = "cancelled"
ACTIVE_STATUSES = (BOOKED, ARRIVED, IN_PROGRESS)


class Client(Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tg_id: Mapped[int | None] = mapped_column(BigInteger, unique=True, index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(100), default="")
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_local)


class Barber(Base):
    __tablename__ = "barbers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(80), default="")
    work_start: Mapped[time] = mapped_column(Time, default=time(9, 0))
    work_end: Mapped[time] = mapped_column(Time, default=time(20, 0))
    tg_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Service(Base):
    __tablename__ = "services"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    duration_min: Mapped[int] = mapped_column(Integer, default=30)
    price_uzs: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (Index("ix_bookings_barber_start", "barber_id", "start_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int | None] = mapped_column(ForeignKey("clients.id"), nullable=True, index=True)
    client_name: Mapped[str] = mapped_column(String(100))
    client_phone: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    barber_id: Mapped[int] = mapped_column(ForeignKey("barbers.id"))
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"))
    start_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    end_at: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(16), default=BOOKED, index=True)
    source: Mapped[str] = mapped_column(String(16), default="app")  # app | queue | walkin
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_local)
    reminded_day: Mapped[bool] = mapped_column(Boolean, default=False)
    reminded_hour: Mapped[bool] = mapped_column(Boolean, default=False)
    notified_next: Mapped[bool] = mapped_column(Boolean, default=False)

    barber: Mapped[Barber] = relationship(lazy="joined", innerjoin=True)
    service: Mapped[Service] = relationship(lazy="joined", innerjoin=True)
