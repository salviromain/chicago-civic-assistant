"""Shared public-demo admission limits, using a separate Postgres role."""

import datetime as dt
import hashlib
import hmac

import psycopg

from app.ratelimit import PACIFIC, Limited, seconds_until_pacific_midnight

DAILY_TOTAL = 100
DAILY_CLIENT = 10
# Bound external verification calls separately, including traffic with invalid tokens.
DAILY_VERIFICATION_TOTAL = 250
DAILY_VERIFICATION_CLIENT = 30

_INCREMENT = """
INSERT INTO demo_quota.daily (day, bucket, requests) VALUES (%s, %s, 1)
ON CONFLICT (day, bucket) DO UPDATE SET requests = daily.requests + 1
WHERE daily.requests < %s
RETURNING requests
"""


def admit(url: str, client: str, secret: str, now: float, *, verification: bool = False) -> Limited | None:
    day = dt.datetime.fromtimestamp(now, PACIFIC).date()
    bucket = hmac.new(secret.encode(), f"{day}:{client}".encode(), hashlib.sha256).hexdigest()
    if verification:
        limits = (
            ("verify-total", DAILY_VERIFICATION_TOTAL, "The demo's bot verification limit has been reached."),
            ("verify-" + bucket, DAILY_VERIFICATION_CLIENT, "Too many verification attempts for your connection."),
        )
    else:
        limits = (
            ("total", DAILY_TOTAL, "The public demo has reached its daily limit."),
            (bucket, DAILY_CLIENT, f"You have reached the limit of {DAILY_CLIENT} live questions for your connection."),
        )
    with psycopg.connect(url, connect_timeout=3) as conn:
        conn.execute("SET LOCAL statement_timeout = '2s'")
        # Lock the global row first so concurrent requests cannot exceed the cap.
        for key, limit, message in limits:
            result = conn.execute(_INCREMENT, (day, key, limit)).fetchone()
            if result is None:
                conn.rollback()
                return Limited(seconds_until_pacific_midnight(now), message)
            if key == "total" and result[0] == 1:
                conn.execute("DELETE FROM demo_quota.daily WHERE day < %s", (day,))
    return None
