"""Business subscriptions through Stripe, plus free-access codes.

Card details never touch this app: people pay on Stripe's own checkout page
(a Stripe Payment Link). When they finish, Stripe sends them back to the app
with a checkout session id, which the app checks with Stripe's API.

Streamlit secrets used (all optional; see README):

    STRIPE_PAYMENT_LINK = "https://buy.stripe.com/..."   # the subscribe button
    STRIPE_SECRET_KEY   = "rk_live_..."                  # restricted key, read-only
    STRIPE_PRICE_LABEL  = "$19 / month"                  # shown on the button
    EZINTEL_FREE_CODES  = ["FRIEND-2026", "..."]         # free business access
"""

from __future__ import annotations

import hmac
import os
import re
from urllib.parse import urlencode

import requests

API = "https://api.stripe.com/v1"


def _secret(name: str, default=None):
    try:
        import streamlit as st
        val = st.secrets.get(name)
        if val:
            return val
    except Exception:
        pass
    return os.environ.get(name, default)


def payment_link() -> str | None:
    return _secret("STRIPE_PAYMENT_LINK")


def price_label() -> str:
    return _secret("STRIPE_PRICE_LABEL", "") or ""


def payments_ready() -> bool:
    return bool(payment_link() and _secret("STRIPE_SECRET_KEY"))


def checkout_url(business: str, email: str = "") -> str:
    """Payment Link with the business name attached, so it shows up in Stripe."""
    ref = re.sub(r"[^A-Za-z0-9_-]+", "_", business.strip())[:200].strip("_") or "business"
    params = {"client_reference_id": ref}
    if email:
        params["prefilled_email"] = email
    return payment_link() + ("&" if "?" in payment_link() else "?") + urlencode(params)


def _get(path: str, params: dict | None = None) -> dict:
    r = requests.get(f"{API}/{path}", params=params, auth=(_secret("STRIPE_SECRET_KEY"), ""), timeout=15)
    r.raise_for_status()
    return r.json()


def verify_checkout(session_id: str) -> dict | None:
    """Return {"email", "business"} if this checkout was paid for, else None."""
    if not re.fullmatch(r"cs_(test|live)_[A-Za-z0-9]+", session_id or ""):
        return None
    try:
        s = _get(f"checkout/sessions/{session_id}")
    except requests.RequestException:
        return None
    if s.get("status") != "complete" or s.get("payment_status") not in ("paid", "no_payment_required"):
        return None
    email = (s.get("customer_details") or {}).get("email") or ""
    business = (s.get("client_reference_id") or "").replace("_", " ")
    return {"email": email, "business": business}


def has_active_subscription(email: str) -> bool:
    """True if this email belongs to a Stripe customer with an active or trialing subscription."""
    email = (email or "").strip()
    if "@" not in email:
        return False
    try:
        customers = _get("customers", {"email": email, "limit": 10}).get("data", [])
        for c in customers:
            for status in ("active", "trialing"):
                subs = _get("subscriptions", {"customer": c["id"], "status": status, "limit": 1})
                if subs.get("data"):
                    return True
    except requests.RequestException:
        return False
    return False


def check_free_code(entered: str) -> bool:
    """Free business access: EZINTEL_FREE_CODES, and the owner's access codes too."""
    from ezintel import access

    entered = (entered or "").strip()
    if not entered:
        return False
    codes = _secret("EZINTEL_FREE_CODES") or []
    if isinstance(codes, str):
        codes = [c.strip() for c in codes.split(",")]
    if any(hmac.compare_digest(entered.upper().encode(), str(c).strip().upper().encode()) for c in codes if str(c).strip()):
        return True
    return access.check_code(entered)


# ---------------------------------------------------------------------------
# Subscriber passes: a signed code (and bookmark link) for getting back in
# after paying, without accounts or passwords. Each use re-checks with Stripe
# that the subscription is still active.
# ---------------------------------------------------------------------------

def _signing_key() -> bytes:
    import hashlib

    key = _secret("EZINTEL_SIGNING_KEY") or _secret("STRIPE_SECRET_KEY") or ""
    return hashlib.sha256(("ezintel-pass:" + key).encode()).digest()


def make_pass(email: str) -> str:
    import base64

    body = base64.urlsafe_b64encode(email.strip().lower().encode()).decode().rstrip("=")
    sig = hmac.new(_signing_key(), body.encode(), "sha256").hexdigest()[:20]
    return f"EZ-{body}.{sig}"


def check_pass(token: str) -> str | None:
    """Return the subscriber's email if the pass is genuine and still subscribed."""
    import base64

    token = (token or "").strip()
    m = re.fullmatch(r"EZ-([A-Za-z0-9_-]+)\.([0-9a-f]{20})", token)
    if not m or not _signing_key() or not _secret("STRIPE_SECRET_KEY"):
        return None
    body, sig = m.groups()
    good = hmac.new(_signing_key(), body.encode(), "sha256").hexdigest()[:20]
    if not hmac.compare_digest(sig, good):
        return None
    email = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)).decode(errors="ignore")
    return email if has_active_subscription(email) else None
