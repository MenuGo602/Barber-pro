# Barber Pro: Telegram Mini App bilan navbat olish

Bitta barbershop uchun navbat tizimi. Mijoz stol ustidagi **QR kodni** skaner qiladi va Telegram Mini App (yoki Telegramsiz veb-versiya) orqali navbat oladi.

**Stek:** FastAPI + PostgreSQL (SQLAlchemy async) + aiogram 3 + oddiy HTML/JS frontend (build kerak emas).

## Imkoniyatlar
- Oldindan bron: usta, xizmat, sana, bo'sh vaqt (ikki kishi bir vaqtni ola olmaydi: usta qatori qulflanadi)
- **«Hozir navbatga turish»**: eng yaqin bo'sh vaqtga avtomatik yozadi, «Siz 3-chisiz, ~40 daqiqa» ko'rinadi
- Telegram bildirishnomalari: tasdiq, 1 kun / 1 soat oldin eslatma, «navbatingiz keyingi», bekor qilish
- Telegramsiz veb-versiya (ism + telefon, **SMS yo'q**) + soxta bronlardan himoya (bir raqamga limit, kelmaganlar hisobi)
- Barber paneli: keldi / boshladi / tugadi / kelmadi, qo'lda qo'shish (walk-in)
- Ega paneli: ustalar, ish vaqti, xizmatlar, narxlar, kunlik jadval, A5 QR karta

## Rollar
| Rol | Kim | Qanday aniqlanadi |
|---|---|---|
| Mijoz | hamma | Telegram yoki veb-kirish |
| Usta | ustalar | ega paneldagi usta kartasiga uning **Telegram ID** si yoziladi |
| Ega | do'kon egasi | `OWNER_IDS` muhit o'zgaruvchisi |

Telegram ID ni bilish uchun botga `/myid` yozing.

## Lokal ishga tushirish
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env          # BOT_TOKEN, OWNER_IDS va boshqalarni to'ldiring
uvicorn app.main:app --reload --env-file .env
```
Brauzerda `http://localhost:8000`. Telegramsiz sinash uchun `.env` da `DEV_MODE=true` qiling va
`http://localhost:8000/?dev=<telegram_id>` ni oching (`OWNER_IDS` dagi ID bilan ega paneli ochiladi).

Docker bilan (Postgres bilan birga): `docker compose up --build`.

Testlar (bazasiz, tarmoqsiz): `python -m unittest discover -s tests -t .`

## Railway ga deploy
1. GitHub ga yuklang, Railway da **New Project → Deploy from GitHub repo**.
2. **Add → Database → PostgreSQL**. Railway `DATABASE_URL` ni o'zi beradi (`postgresql://` formati avtomatik moslanadi).
3. App servisi **Variables** bo'limiga `.env.example` dagi `BOT_TOKEN`, `BOT_USERNAME`, `OWNER_IDS`, `SHOP_NAME`, `SECRET_KEY` (ixtiyoriy tasodifiy qator) ni kiriting. `SEED_DEMO` ni birinchi marta `true` qilsangiz, demo ustalar/xizmatlar qo'shiladi, keyin `false` qiling.
4. **Settings → Networking → Generate Domain**, so'ng chiqqan `https://...up.railway.app` ni `PUBLIC_URL` ga yozing va qayta deploy qiling.
5. Dockerfile avtomatik topiladi. Jadvallar ilova ishga tushganda o'zi yaratiladi.

> Bot polling rejimida ishlaydi, shuning uchun servisni **bitta nusxada** ishga tushiring (replicas = 1).

## BotFather sozlamasi
- `/newbot` bilan bot yarating, tokenni `BOT_TOKEN` ga yozing.
- Botni `/start` bosganda «Navbat olish» tugmasi chiqadi, pastdagi menyu tugmasi ham Mini App ni ochadi (`PUBLIC_URL` https bo'lsa).

## QR kod qanday ishlaydi
QR **`PUBLIC_URL`** ni kodlaydi (Ega paneli → «8. A5 QR karta» → chop etish).
- Telegram ichida ochilsa: Mini App darrov ishlaydi.
- Oddiy brauzerda ochilsa: ism + telefon bilan kirish (SMS yo'q) va «Telegramda ochish» havolasi chiqadi.

## Loyiha tuzilishi
```
app/
  main.py        FastAPI, lifespan (baza, bot, eslatmalar), static frontend
  config.py      muhit o'zgaruvchilari
  models.py      Client, Barber, Service, Booking
  slots.py       bo'sh vaqt hisoblash (toza funksiyalar)
  services.py    bron yaratish, navbat o'rni, umumiy holat
  security.py    Telegram initData va veb-token tekshiruvi
  deps.py        autentifikatsiya va rollar
  notify.py      Telegram xabarlari
  bot.py         aiogram: /start, /myid
  reminders.py   1 kun / 1 soat oldin eslatma sikli
  routers/       public, client, staff, owner
web/             index.html, style.css, app.js (Mini App)
tests/           birlik testlar
```

## Eslatma va cheklovlar
- Barcha vaqtlar do'kon vaqtida (`TIMEZONE`, standart Asia/Tashkent) saqlanadi.
- Veb-versiya SMS-tasdiqsiz ishlaydi: shu sababli telefon raqam o'zi hech narsaga ruxsat bermaydi, har kirish brauzerga alohida token beradi. Bir raqamdan faol navbat soni cheklangan (`MAX_ACTIVE_PER_PHONE`).
- Migratsiyalar hozircha yo'q: jadvallar `create_all` bilan yaratiladi. Sxema o'zgarsa, Alembic qo'shish kerak bo'ladi.
