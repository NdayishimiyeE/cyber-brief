"""Send the brief via the Resend email API."""
from __future__ import annotations

import logging
import time

import requests

log = logging.getLogger(__name__)

RESEND_URL = "https://api.resend.com/emails"


def send_email(api_key: str, sender: str, to: str, subject: str, html_body: str, text_body: str) -> str:
    payload = {
        "from": sender,
        "to": [addr.strip() for addr in to.split(",") if addr.strip()],
        "subject": subject,
        "html": html_body,
        "text": text_body,
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    last_error = ""
    for attempt in range(3):
        resp = requests.post(RESEND_URL, json=payload, headers=headers, timeout=30)
        if resp.ok:
            email_id = resp.json().get("id", "")
            log.info("Email sent (id=%s)", email_id)
            return email_id
        last_error = f"{resp.status_code}: {resp.text[:300]}"
        # Retry only on rate limits / server errors
        if resp.status_code not in (429, 500, 502, 503, 504):
            break
        time.sleep(2 ** attempt * 5)
    raise RuntimeError(f"Resend API error {last_error}")
