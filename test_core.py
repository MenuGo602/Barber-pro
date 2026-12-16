"""Toza mantiq testlari (bazasiz, tarmoqsiz): python -m unittest discover -s tests -t ."""
import hashlib
import hmac
import json
import time
import unittest
from datetime import date, datetime, time as dtime
from urllib.parse import urlencode

from app.config import normalize_db_url
from app.security import make_web_token, read_web_token, validate_init_data
from app.slots import generate_slots, overlaps
from app.utils import normalize_phone, parse_hours

DAY = date(2026, 12, 16)


def dt(h, m=0):
    return datetime(2026, 12, 16, h, m)


def make_init_data(token, user, auth_date):
    data = {"auth_date": str(auth_date), "query_id": "AAH", "user": json.dumps(user, separators=(",", ":"))}
    check = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    data["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(data)


class SlotTests(unittest.TestCase):
    def test_free_day(self):
        slots = generate_slots(DAY, dtime(9), dtime(12), 60, [], 30)
        self.assertEqual(slots, [dt(9), dt(9, 30), dt(10), dt(10, 30), dt(11)])

    def test_busy_interval_blocks_overlaps_only(self):
        slots = generate_slots(DAY, dtime(9), dtime(12), 60, [(dt(10), dt(11))], 30)
        self.assertEqual(slots, [dt(9), dt(11)])  # 9:00-10:00 va 11:00-12:00 to'qnashmaydi

    def test_earliest_cuts_past(self):
        slots = generate_slots(DAY, dtime(9), dtime(12), 60, [], 30, earliest=dt(10, 15))
        self.assertEqual(slots, [dt(10, 30), dt(11)])

    def test_too_long_service(self):
        self.assertEqual(generate_slots(DAY, dtime(9), dtime(10), 70, [], 15), [])

    def test_invalid_hours_and_params(self):
        self.assertEqual(generate_slots(DAY, dtime(12), dtime(9), 30, [], 15), [])
        self.assertEqual(generate_slots(DAY, dtime(9), dtime(12), 0, [], 15), [])

    def test_overlaps_edges(self):
        self.assertFalse(overlaps(dt(9), dt(10), dt(10), dt(11)))
        self.assertTrue(overlaps(dt(9), dt(10, 1), dt(10), dt(11)))


class UtilTests(unittest.TestCase):
    def test_phone(self):
        self.assertEqual(normalize_phone("+998 90 123-45-67"), "+998901234567")
        self.assertEqual(normalize_phone("901234567"), "+998901234567")
        self.assertEqual(normalize_phone("998901234567"), "+998901234567")
        for bad in ("", "abc", "12345", "+998(90)"):
            with self.assertRaises(ValueError):
                normalize_phone(bad)

    def test_hours(self):
        self.assertEqual(parse_hours("09:00 - 20:00"), (dtime(9), dtime(20)))
        self.assertEqual(parse_hours("9:30–18:15"), (dtime(9, 30), dtime(18, 15)))
        for bad in ("", "9-20", "20:00 - 09:00", "09:00 - 25:00"):
            with self.assertRaises(ValueError):
                parse_hours(bad)

    def test_db_url(self):
        self.assertEqual(normalize_db_url("postgres://u:p@h:5432/d"), "postgresql+asyncpg://u:p@h:5432/d")
        self.assertEqual(normalize_db_url("postgresql://u@h/d"), "postgresql+asyncpg://u@h/d")
        self.assertEqual(normalize_db_url("sqlite+aiosqlite:///x.db"), "sqlite+aiosqlite:///x.db")


class SecurityTests(unittest.TestCase):
    TOKEN = "123456:TEST-TOKEN"

    def test_init_data_ok(self):
        raw = make_init_data(self.TOKEN, {"id": 42, "first_name": "Ali"}, int(time.time()))
        user = validate_init_data(raw, self.TOKEN)
        self.assertEqual(user["id"], 42)

    def test_init_data_tampered_or_wrong_token(self):
        raw = make_init_data(self.TOKEN, {"id": 42, "first_name": "Ali"}, int(time.time()))
        self.assertIsNone(validate_init_data(raw.replace("Ali", "Eve"), self.TOKEN))
        self.assertIsNone(validate_init_data(raw, "999:OTHER"))
        self.assertIsNone(validate_init_data("", self.TOKEN))
        self.assertIsNone(validate_init_data("garbage", self.TOKEN))

    def test_init_data_expired(self):
        raw = make_init_data(self.TOKEN, {"id": 1}, int(time.time()) - 90000)
        self.assertIsNone(validate_init_data(raw, self.TOKEN))

    def test_web_token(self):
        token = make_web_token(7, "secret", now=1000)
        self.assertEqual(read_web_token(token, "secret", now=1001), 7)
        self.assertIsNone(read_web_token(token, "other", now=1001))
        self.assertIsNone(read_web_token(token, "secret", now=1000 + 31 * 86400))
        self.assertIsNone(read_web_token(token[:-1] + ("0" if token[-1] != "0" else "1"), "secret", now=1001))
        self.assertIsNone(read_web_token("bad", "secret"))


if __name__ == "__main__":
    unittest.main()
