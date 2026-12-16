"""Sozlamalar. Hammasi muhit o'zgaruvchilaridan o'qiladi (.env.example ga qarang)."""
import hashlib
import logging
import os
import secrets
from dataclasses import dataclass
from functools import lru_cache

log = logging.getLogger(__name__)


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


def _int_list(name: str) -> tuple[int, ...]:
    out: list[int] = []
    for part in os.getenv(name, "").replace(";", ",").split(","):
        part = part.strip()
        if part.lstrip("-").isdigit():
            out.append(int(part))
    return tuple(out)


def normalize_db_url(url: str) -> str:
    """Railway `postgres://` yoki `postgresql://` beradi, bizga asyncpg drayveri kerak."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://"):]
    return url


@dataclass(frozen=True)
class Settings:
    bot_token: str
    bot_username: str
    run_bot: bool
    database_url: str
    public_url: str
    secret_key: str
    owner_ids: tuple[int, ...]
    shop_name: str
    shop_address: str
    timezone: str
    slot_step_min: int
    lead_min: int
    max_days_ahead: int
    max_active_per_phone: int
    no_show_limit: int
    dev_mode: bool
    seed_demo: bool


@lru_cache
def get_settings() -> Settings:
    bot_token = os.getenv("BOT_TOKEN", "").strip()
    secret = os.getenv("SECRET_KEY", "").strip()
    if not secret:
        if bot_token:
            secret = hashlib.sha256(("web-token:" + bot_token).encode()).hexdigest()
        else:
            secret = secrets.token_hex(32)
            log.warning("SECRET_KEY berilmagan: veb-tokenlar qayta ishga tushganda yaroqsiz bo'ladi")
    return Settings(
        bot_token=bot_token,
        bot_username=os.getenv("BOT_USERNAME", "").strip().lstrip("@"),
        run_bot=_bool("RUN_BOT", True),
        database_url=normalize_db_url(os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./barber.db")),
        public_url=os.getenv("PUBLIC_URL", "").strip().rstrip("/"),
        secret_key=secret,
        owner_ids=_int_list("OWNER_IDS"),
        shop_name=os.getenv("SHOP_NAME", "Royal Cut Barber").strip() or "Barbershop",
        shop_address=os.getenv("SHOP_ADDRESS", "").strip(),
        timezone=os.getenv("TIMEZONE", "Asia/Tashkent").strip(),
        slot_step_min=max(5, _int("SLOT_STEP_MIN", 15)),
        lead_min=max(0, _int("BOOKING_LEAD_MIN", 5)),
        max_days_ahead=max(1, _int("BOOKING_MAX_DAYS", 14)),
        max_active_per_phone=max(1, _int("MAX_ACTIVE_PER_PHONE", 2)),
        no_show_limit=max(1, _int("NO_SHOW_LIMIT", 3)),
        dev_mode=_bool("DEV_MODE", False),
        seed_demo=_bool("SEED_DEMO", False),
    )
