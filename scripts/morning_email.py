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
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from html import escape
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Australia/Brisbane")
APP_URL = os.environ.get("EZINTEL_APP_URL", "")
COLOURS = {"high": ("#D93025", "Fix this first"), "med": ("#D4A000", "Worth checking soon"),
           "low": ("#1F6FD1", "Small thing"), "ok": ("#1E8E3E", "All good")}
RANK = {"ok": 0, "low": 1, "med": 2, "high": 3}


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


def build(latest: dict | None, history: list[dict], now: datetime | None = None) -> tuple[str, str, str]:
    """Returns (subject, plain text, html)."""
    now = now or datetime.now(timezone.utc)
    day = now.astimezone(TZ).strftime("%A %d %B")
    if not latest:
        text = "No scan results yet. Check that the 24/7 scans are switched on."
        return f"EZIntel morning report, {day}: no results yet", text, f"<p>{escape(text)}</p>"

    rows = latest.get("rows", [])
    since = now - timedelta(hours=24)
    recent = [r for r in history if datetime.fromisoformat(r["ran_at"]) >= since]
    # Anything that went red or down at any point in the last day, even if it's fine now.
    red_today = sorted({(x["Company"], x["Check"]) for r in recent for x in r.get("rows", [])
                        if x.get("Level") == "high"})

    by_company: dict[str, list[dict]] = {}
    for r in rows:
        by_company.setdefault(r["Company"], []).append(r)

    n_red = sum(r["Level"] == "high" for r in rows)
    n_yellow = sum(r["Level"] == "med" for r in rows)
    if n_red:
        headline = f"{n_red} thing(s) to fix first"
    elif n_yellow:
        headline = f"{n_yellow} thing(s) worth checking"
    else:
        headline = "all green"
    subject = f"EZIntel morning report, {day}: {headline}"

    ran = datetime.fromisoformat(latest["ran_at"]).astimezone(TZ).strftime("%I:%M %p").lstrip("0")
    lines = [f"Good morning! Here's what EZIntel found. Last scan: {ran} Brisbane time, "
             f"{len(recent)} scan(s) in the last 24 hours.", ""]
    html = [f"<p>Good morning! Here's what EZIntel found. Last scan: <b>{ran}</b> Brisbane time, "
            f"{len(recent)} scan(s) in the last 24 hours.</p>"]

    if not n_red and not n_yellow:
        lines += ["Everything is green. Nothing to do today!", ""]
        html.append("<p><b style='color:#1E8E3E'>&#9679; Everything is green.</b> Nothing to do today!</p>")

    for company, items in by_company.items():
        worst = max(items, key=lambda x: RANK.get(x["Level"], 0))["Level"]
        colour, word = COLOURS.get(worst, COLOURS["low"])
        lines.append(f"{company}: {word}")
        html.append(f"<h3 style='margin:14px 0 4px'><span style='color:{colour}'>&#9679;</span> "
                    f"{escape(company)} <span style='font-weight:normal;color:#5A6B82'>({word})</span></h3><ul>")
        for x in sorted(items, key=lambda x: -RANK.get(x["Level"], 0)):
            c, w = COLOURS.get(x["Level"], COLOURS["low"])
            lines.append(f"  - [{w}] {x['Check']}: {x['Result']}")
            html.append(f"<li><span style='color:{c}'>&#9679;</span> <b>{escape(x['Check'])}:</b> "
                        f"{escape(x['Result'])}</li>")
        html.append("</ul>")
        lines.append("")

    if red_today:
        lines.append("Went red at some point in the last 24 hours:")
        html.append("<p><b>Went red at some point in the last 24 hours:</b></p><ul>")
        for company, check in red_today:
            lines.append(f"  - {company} / {check}")
            html.append(f"<li>{escape(company)} / {escape(check)}</li>")
        html.append("</ul>")
        lines.append("")

    tip = ("What do I do now? Open EZIntel and read the \"What do I do now?\" guide on that tab. "
           "Remember: only look, never touch other people's websites.")
    lines.append(tip)
    html.append(f"<p>{escape(tip)}</p>")
    if APP_URL:
        lines.append(f"Open EZIntel: {APP_URL}")
        html.append(f"<p><a href='{escape(APP_URL)}'>Open EZIntel</a></p>")
    lines.append("\nKey: red = fix this first, yellow = worth checking soon, blue = small thing, green = all good.")
    html.append("<p style='color:#5A6B82;font-size:13px'>Key: "
                + " &nbsp; ".join(f"<span style='color:{c}'>&#9679;</span> {w}" for c, w in COLOURS.values())
                + "</p>")
    body_html = ("<div style='font-family:Arial,sans-serif;color:#14243B;max-width:640px'>"
                 + "".join(html) + "</div>")
    return subject, "\n".join(lines), body_html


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
