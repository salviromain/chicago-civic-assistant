"""Server-side verification of single-use reCAPTCHA checkbox tokens."""

from functools import lru_cache

import google.auth
from google.auth.transport.requests import AuthorizedSession

from app.config import Settings


@lru_cache(maxsize=1)
def _credentials():
    credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    return credentials


def verify(token: str, settings: Settings, *, user_agent: str, ip_address: str | None) -> bool:
    event = {
        "token": token,
        "siteKey": settings.demo_recaptcha_site_key,
        "userAgent": user_agent[:512],
    }
    if ip_address:
        event["userIpAddress"] = ip_address
    url = f"https://recaptchaenterprise.googleapis.com/v1/projects/{settings.demo_recaptcha_project}/assessments"
    with AuthorizedSession(_credentials(), refresh_timeout=3) as session:
        response = session.post(url, json={"event": event}, timeout=3, max_allowed_time=7)
        if response.status_code == 400:
            return False
        response.raise_for_status()
        token_properties = response.json().get("tokenProperties", {})
    return (token_properties.get("valid") is True
            and token_properties.get("hostname") == settings.demo_recaptcha_hostname)
