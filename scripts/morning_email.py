"""Morning email: a short summary of the latest 24/7 scans, sent once a day.

Used by .github/workflows/morning-email.yml. Reads the scan results from the
scan-results branch and emails a simple green / yellow / red summary.

The email settings live in GitHub Actions secrets (never in this public code):
    EMAIL_TO        who gets the email (several: separate with commas)
    SMTP_USER       the email account that sends it, e.g. yourname@gmail.com
    SMTP_PASSWORD   an "app password" for that account (not the normal password)
    SMTP_HOST       optional, default smtp.gmail.com (Yahoo: smtp.mail.yahoo.com)
    SMTP_PORT       optional, default 465

Without them it just prints the summary, so nothing breaks.

Usage:  python scripts/morning_email.py RESULTS_DIR
"""

from __future__ import annotations

import json
import os
import smtplib
import ssl
import sys
from email.message import EmailMessage

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from ezintel.morning import build  # noqa: E402


def load(results_dir: str) -> tuple[dict | None, list[dict]]:
    latest, history = None, []
    p = os.path.join(results_dir, "latest.json")
    if os.path.exists(p):
        with open(p) as f:
            latest = json.load(f)
    p = os.path.join(results_dir, "history.jsonl")
    if os.path.exists(p):
        with open(p) as f:
            history = [json.loads(ln) for ln in f if ln.strip()]
    return latest, history


def send(subject: str, text: str, html: str) -> bool:
    to = os.environ.get("EMAIL_TO", "").strip()
    user = os.environ.get("SMTP_USER", "").strip()
    password = os.environ.get("SMTP_PASSWORD", "").strip()
    if not (to and user and password):
        print("Email settings not set up yet (EMAIL_TO, SMTP_USER, SMTP_PASSWORD), so nothing was sent.")
        return False
    host = os.environ.get("SMTP_HOST", "").strip() or "smtp.gmail.com"
    port = int(os.environ.get("SMTP_PORT", "").strip() or 465)
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, f"EZIntel <{user}>", to
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    ctx = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, context=ctx, timeout=30) as s:
            s.login(user, password)
            s.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=30) as s:
            s.starttls(context=ctx)
            s.login(user, password)
            s.send_message(msg)
    print("Morning email sent.")
    return True


def main(results_dir: str) -> None:
    subject, text, html = build(*load(results_dir))
    print(subject + "\n\n" + text)
    send(subject, text, html)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results")
