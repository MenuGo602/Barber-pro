"""aiogram boti: /start, /myid va Mini App tugmasi. Bildirishnomalar app/notify.py da."""
import asyncio
import logging

from aiogram import Bot, Dispatcher, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import (InlineKeyboardButton, InlineKeyboardMarkup, MenuButtonWebApp,
                           Message, WebAppInfo)

from app import notify
from app.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()
router = Router()
dp = Dispatcher()
dp.include_router(router)


def _is_https() -> bool:
    return settings.public_url.startswith("https://")


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    text = f"Assalomu alaykum! {settings.shop_name} navbat botiga xush kelibsiz.\nNavbat olish uchun tugmani bosing."
    markup = None
    if _is_https():
        markup = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="✂️ Navbat olish", web_app=WebAppInfo(url=settings.public_url))
        ]])
    await message.answer(text, reply_markup=markup)


@router.message(Command("myid"))
async def cmd_myid(message: Message) -> None:
    if message.from_user:
        await message.answer(f"Sizning Telegram ID: {message.from_user.id}")


class BotRunner:
    def __init__(self) -> None:
        self.bot: Bot | None = None
        self.task: asyncio.Task | None = None

    async def start(self) -> None:
        if not (settings.run_bot and settings.bot_token):
            log.warning("Bot ishga tushirilmadi (BOT_TOKEN yo'q yoki RUN_BOT=false)")
            return
        self.bot = Bot(token=settings.bot_token)
        notify.set_bot(self.bot)
        try:
            await self.bot.delete_webhook(drop_pending_updates=False)
            if _is_https():
                await self.bot.set_chat_menu_button(
                    menu_button=MenuButtonWebApp(text="Navbat", web_app=WebAppInfo(url=settings.public_url)))
        except Exception as exc:
            log.warning("Bot sozlamasi bajarilmadi: %s", exc)
        self.task = asyncio.create_task(self._poll())

    async def _poll(self) -> None:
        try:
            await dp.start_polling(self.bot, handle_signals=False)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Bot polling to'xtadi")

    async def stop(self) -> None:
        if self.task is not None:
            try:
                await dp.stop_polling()
            except Exception:
                pass
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
        if self.bot is not None:
            await self.bot.session.close()
