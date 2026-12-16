"""Telegram initData tekshiruvi va veb-tokenlar (framework'siz, test qilish oson)."""
import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl


def validate_init_data(init_data: str, bot_token: str, max_age_sec: int = 86400) -> dict | None:
    """Telegram Mini App initData imzosini tekshiradi. To'g'ri bo'lsa foydalanuvchi dict'ini qaytaradi."""
    if not init_data or not bot_token:
        return None
    try:
        pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        return None
    data = dict(pairs)
    received_hash = data.pop("hash", None)
    if not received_hash:
        return None
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received_hash):
        return None
    try:
        auth_date = int(data.get("auth_date", "0"))
        if time.time() - auth_date > max_age_sec:
            return None
        user = json.loads(data.get("user", ""))
        if not isinstance(user, dict) or "id" not in user:
            return None
        return user
    except (ValueError, TypeError):
        return None


def _sign(payload: str, secret: str) -> str:
    return hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()


def make_web_token(client_id: int, secret: str, ttl_sec: int = 30 * 86400, now: float | None = None) -> str:
    expires = int((now if now is not None else time.time()) + ttl_sec)
    payload = f"{client_id}.{expires}"
    return f"{payload}.{_sign(payload, secret)}"


def read_web_token(token: str, secret: str, now: float | None = None) -> int | None:
    try:
        client_id, expires, signature = token.split(".")
        payload = f"{client_id}.{expires}"
        if not hmac.compare_digest(_sign(payload, secret), signature):
            return None
        if int(expires) < (now if now is not None else time.time()):
            return None
        return int(client_id)
    except (ValueError, AttributeError):
        return None
