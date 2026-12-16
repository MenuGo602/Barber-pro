FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv

COPY ["requirements (4).txt", "requirements.txt"]
RUN pip install --no-cache-dir -r requirements.txt

COPY ["__init__ (3).py", "app/__init__.py"]
COPY ["main (1).py", "app/main.py"]
COPY ["config (2).py", "app/config.py"]
COPY ["bot (5).py", "app/bot.py"]
COPY ["db.py", "app/db.py"]
COPY ["models.py", "app/models.py"]
COPY ["schemas.py", "app/schemas.py"]
COPY ["services.py", "app/services.py"]
COPY ["slots.py", "app/slots.py"]
COPY ["security.py", "app/security.py"]
COPY ["deps.py", "app/deps.py"]
COPY ["notify.py", "app/notify.py"]
COPY ["reminders.py", "app/reminders.py"]
COPY ["seed.py", "app/seed.py"]
COPY ["timeutil.py", "app/timeutil.py"]
COPY ["utils.py", "app/utils.py"]

COPY ["__init__ (4).py", "app/routers/__init__.py"]
COPY ["public.py", "app/routers/public.py"]
COPY ["client.py", "app/routers/client.py"]
COPY ["staff.py", "app/routers/staff.py"]
COPY ["owner.py", "app/routers/owner.py"]

COPY ["index (7).html", "web/index.html"]
COPY ["style (1).css", "web/style.css"]
COPY ["app (1).js", "web/app.js"]

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
