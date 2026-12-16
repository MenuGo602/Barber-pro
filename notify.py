"""Telegram bildirishnomalari. Xatolar ilovani to'xtatmaydi (best-effort)."""
import logging
from datetime import datetime

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from app.config import get_settings
from app.timeutil import fmt_dt, fmt_price

log = logging.getLogger(__name__)
settings = get_settings()
_bot = None


def set_bot(bot) -> None:
    global _bot
    _bot = bot


def _app_markup() -> InlineKeyboardMarkup | None:
    if not settings.public_url.startswith("https://"):
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Ilovani ochish", web_app=WebAppInfo(url=settings.public_url))
    ]])


async def send(tg_id: int | None, text: str, app_button: bool = False) -> bool:
    if _bot is None or not tg_id:
        return False
    try:
        await _bot.send_message(tg_id, text, reply_markup=_app_markup() if app_button else None)
        return True
    except Exception as exc:  # foydalanuvchi botni bloklagan bo'lishi mumkin va h.k.
        log.warning("Telegram xabari yuborilmadi (%s): %s", tg_id, exc)
        return False


def staff_ids(barber_tg_id: int | None) -> list[int]:
    """Usta Telegramga ulangan bo'lsa unga, aks holda egalarga."""
    return [barber_tg_id] if barber_tg_id else list(settings.owner_ids)


def _when(info: dict) -> str:
    return fmt_dt(datetime.fromisoformat(info["start_at"]))


async def booking_created(info: dict, client_tg_id: int | None, staff: list[int]) -> None:
    await send(client_tg_id,
               f"✅ Navbatingiz qabul qilindi\n\nUsta: {info['barber_name']}\nXizmat: {info['service_name']}\n"
               f"Vaqt: {_when(info)}\nNarx: {fmt_price(info['price_uzs'])} so'm", app_button=True)
    for sid in dict.fromkeys(staff):
        if sid != client_tg_id:
            await send(sid, f"🆕 Yangi navbat\n\n{info['client_name']} · {info['client_phone'] or '-'}\n"
                            f"{info['service_name']} · {_when(info)} · {info['barber_name']}")


async def cancelled_by_client(info: dict, staff: list[int]) -> None:
    for sid in dict.fromkeys(staff):
        await send(sid, f"❌ Navbat bekor qilindi\n\n{info['client_name']} · {info['service_name']}\n{_when(info)}")


async def cancelled_by_staff(info: dict, client_tg_id: int | None) -> None:
    await send(client_tg_id, f"❌ Navbatingiz bekor qilindi ({_when(info)}).\nIltimos, boshqa vaqtni tanlang.",
               app_button=True)


async def you_are_next(info: dict, client_tg_id: int | None) -> None:
    await send(client_tg_id, f"⏳ Navbatingiz yaqinlashdi!\n\nKeyingi navbat sizniki ({info['time']}, usta {info['barber_name']}). "
                             f"Iltimos, tayyor bo'ling.", app_button=True)


async def reminder(info: dict, client_tg_id: int | None, kind: str) -> None:
    lead = "Ertaga" if kind == "day" else "1 soatdan keyin"
    await send(client_tg_id, f"🔔 Eslatma: {lead} navbatingiz bor\n\nUsta: {info['barber_name']}\n"
                             f"Xizmat: {info['service_name']}\nVaqt: {_when(info)}", app_button=True)
