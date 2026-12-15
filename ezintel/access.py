"""Access codes for owner-only tools (like the full auto-scan).

Codes live in Streamlit secrets, never in the code:

    EZINTEL_ACCESS_CODES = ["long-code-for-me", "long-code-for-a-friend"]

Give each person their own code, so you can remove one person's access by
deleting their code.
"""

from __future__ import annotations

import hmac
import os


def _codes() -> list[str]:
    codes = None
    try:
        import streamlit as st
        codes = st.secrets.get("EZINTEL_ACCESS_CODES")
    except Exception:
        pass
    if codes is None:
        env = os.environ.get("EZINTEL_ACCESS_CODES", "")
        codes = [c.strip() for c in env.split(",")]
    if isinstance(codes, str):
        codes = [codes]
    return [str(c) for c in codes if str(c).strip()]


def is_configured() -> bool:
    from ezintel.owner_codes import OWNER_CODE_HASHES

    return bool(_codes() or OWNER_CODE_HASHES)


def check_code(entered: str) -> bool:
    entered = (entered or "").strip()
    if not entered:
        return False
    from ezintel import owner_codes

    if owner_codes.check(entered):
        return True
    # Constant-time comparison, so the code can't be guessed by timing.
    return any(hmac.compare_digest(entered.encode(), c.encode()) for c in _codes())
