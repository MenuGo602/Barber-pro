from datetime import date, time
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.utils import normalize_phone, parse_hours


def _clean_name(value: str) -> str:
    value = (value or "").strip()
    if not value:
        raise ValueError("Ismni kiriting")
    return value


class WebLogin(BaseModel):
    name: str = Field(max_length=100)
    phone: str

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str) -> str:
        return _clean_name(v)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return normalize_phone(v)


class BookingCreate(BaseModel):
    barber_id: int
    service_id: int
    day: date
    at: time
    client_name: str = Field(max_length=100)
    client_phone: str

    @field_validator("client_name")
    @classmethod
    def check_name(cls, v: str) -> str:
        return _clean_name(v)

    @field_validator("client_phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return normalize_phone(v)


class QueueJoin(BaseModel):
    service_id: int
    barber_id: int | None = None
    client_name: str = Field(max_length=100)
    client_phone: str

    @field_validator("client_name")
    @classmethod
    def check_name(cls, v: str) -> str:
        return _clean_name(v)

    @field_validator("client_phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return normalize_phone(v)


class WalkinIn(BaseModel):
    client_name: str = Field(max_length=100)
    client_phone: str | None = None
    barber_id: int
    service_id: int
    at: time | None = None

    @field_validator("client_name")
    @classmethod
    def check_name(cls, v: str) -> str:
        return _clean_name(v)

    @field_validator("client_phone")
    @classmethod
    def check_phone(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        return normalize_phone(v)


class StatusIn(BaseModel):
    status: Literal["arrived", "in_progress", "done", "no_show", "cancelled"]


class BarberIn(BaseModel):
    name: str = Field(max_length=80)
    role: str = Field(default="", max_length=80)
    work_hours: str = "09:00 - 20:00"
    tg_id: int | None = None
    active: bool = True

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str) -> str:
        return _clean_name(v)

    @field_validator("work_hours")
    @classmethod
    def check_hours(cls, v: str) -> str:
        parse_hours(v)
        return v


class BarberPatch(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    role: str | None = Field(default=None, max_length=80)
    work_hours: str | None = None
    tg_id: int | None = None
    active: bool | None = None

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str | None) -> str | None:
        return None if v is None else _clean_name(v)

    @field_validator("work_hours")
    @classmethod
    def check_hours(cls, v: str | None) -> str | None:
        if v is not None:
            parse_hours(v)
        return v


class ServiceIn(BaseModel):
    name: str = Field(max_length=100)
    duration_min: int = Field(default=30, ge=5, le=480)
    price_uzs: int = Field(default=0, ge=0, le=100_000_000)
    active: bool = True

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str) -> str:
        return _clean_name(v)


class ServicePatch(BaseModel):
    name: str | None = Field(default=None, max_length=100)
    duration_min: int | None = Field(default=None, ge=5, le=480)
    price_uzs: int | None = Field(default=None, ge=0, le=100_000_000)
    active: bool | None = None

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str | None) -> str | None:
        return None if v is None else _clean_name(v)
