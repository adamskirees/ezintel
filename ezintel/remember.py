"""Keep a visitor's place when they refresh the page.

Streamlit forgets everything on a refresh. So the page address gets a random
'?me=...' tag, and the visitor's latest results and sign-ins are saved on the
server under that tag. A refresh keeps the address, so everything comes back.

- Nothing is stored in the visitor's browser, and the tag is random (it can't be guessed).
- Anyone who is given the full link gets the same place, so don't share it.
- Saved places last 30 days. A big app restart or redeploy on Streamlit Cloud wipes them.
"""

from __future__ import annotations

import os
import pickle
import re
import secrets
import time

import streamlit as st

DIR = os.environ.get("EZINTEL_REMEMBER_DIR",
                     os.path.join(os.path.dirname(__file__), "..", "data", "remembered"))
PARAM = "me"
MAX_AGE = 30 * 24 * 3600

# Sign-ins, choices and results worth keeping. Typed-in codes are never kept.
KEYS = ("mode_chosen", "business", "unlocked", "biz_access", "biz_email", "biz_name", "verified",
        "watchlist", "wl_loaded", "wl_open", "show_autoscan", "priority",
        "backdoor_df", "autoscan", "outage", "gamestatus")
PREFIXES = ("watch_",)
_TOKEN = re.compile(r"^[A-Za-z0-9_-]{20,40}$")


def _path(token: str) -> str:
    return os.path.join(DIR, token + ".pkl")


def _token() -> str | None:
    t = st.query_params.get(PARAM)
    return t if t and _TOKEN.match(t) else None


def restore() -> None:
    """Call at the very top of the app, before any widgets."""
    if st.session_state.get("_restored"):
        return
    st.session_state._restored = True
    t = _token()
    if not t:
        return
    try:
        if time.time() - os.path.getmtime(_path(t)) > MAX_AGE:
            os.remove(_path(t))
            return
        with open(_path(t), "rb") as f:
            saved = pickle.load(f)
    except (OSError, pickle.PickleError, EOFError, AttributeError, ImportError):
        return
    for k, v in saved.items():
        if k not in st.session_state:
            st.session_state[k] = v


def save() -> None:
    """Call at the end of each run. Only starts saving once there's something worth keeping."""
    keep = {k: v for k, v in st.session_state.items()
            if (k in KEYS or k.startswith(PREFIXES)) and v is not None}
    if not keep.get("mode_chosen"):
        return
    t = _token()
    if not t:
        t = secrets.token_urlsafe(18)
        st.query_params[PARAM] = t
    try:
        os.makedirs(DIR, exist_ok=True)
        tmp = _path(t) + ".tmp"
        with open(tmp, "wb") as f:
            pickle.dump(keep, f)
        os.replace(tmp, _path(t))
    except (OSError, pickle.PickleError, TypeError, AttributeError):
        pass
