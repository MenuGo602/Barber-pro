import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.bot import BotRunner
from app.config import get_settings
from app.db import init_db
from app.reminders import reminder_loop
from app.routers import client, owner, public, staff
from app.seed import seed_demo

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
settings = get_settings()
WEB_DIR = Path(__file__).resolve().parent.parent / "web"
bot_runner = BotRunner()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    if settings.seed_demo:
        await seed_demo()
    await bot_runner.start()
    reminders = asyncio.create_task(reminder_loop())
    try:
        yield
    finally:
        reminders.cancel()
        await asyncio.gather(reminders, return_exceptions=True)
        await bot_runner.stop()


app = FastAPI(title="Barber Pro", lifespan=lifespan)

app.include_router(public.router, prefix="/api")
app.include_router(client.router, prefix="/api")
app.include_router(staff.router, prefix="/api")
app.include_router(owner.router, prefix="/api")


@app.get("/health")
async def health():
    return {"ok": True}


# Frontend (Mini App) — eng oxirida, API yo'llaridan keyin
app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")
