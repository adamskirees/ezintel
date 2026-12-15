"""Send an alert when a scan finds something high-risk.

Set ALERT_WEBHOOK_URL in Streamlit secrets (or as an environment variable) to a
Discord, Slack or Microsoft Teams incoming-webhook URL. If it isn't set, alerts
are only shown on the page.
"""

from __future__ import annotations

import os

import requests


def _webhook_url() -> str | None:
    try:
        import streamlit as st
        url = st.secrets.get("ALERT_WEBHOOK_URL")
        if url:
            return url
    except Exception:
        pass
    return os.environ.get("ALERT_WEBHOOK_URL")


def send_alert(title: str, body: str) -> bool:
    url = _webhook_url()
    if not url:
        return False
    text = f"🚨 EZIntel alert: {title}\n{body}"
    try:
        # "content" is read by Discord, "text" by Slack and Teams.
        r = requests.post(url, json={"content": text[:1900], "text": text}, timeout=10)
        return r.ok
    except requests.RequestException:
        return False
