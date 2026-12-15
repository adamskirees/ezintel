"""Owner codes kept in the code itself, so the owner never has to edit Streamlit Secrets.

Only a salted, slow hash of each code is stored here (PBKDF2-SHA256, 600,000 rounds),
never the code itself, so it's safe in a public repository as long as the code is a
long phrase. To make a new entry:

    python -m ezintel.owner_codes "your long secret phrase"
"""

from __future__ import annotations

import hashlib
import hmac
import os
import sys

ROUNDS = 600_000

# Each entry: (salt hex, hash hex). Codes are compared ignoring case and extra spaces.
OWNER_CODE_HASHES: list[tuple[str, str]] = [
    ("2d3636879328765ad4ddb7709512f480", "fc87a69821e0ac266e4a901ee6d14cb77d2197952ebc436034b98910cc844fcc"),  # Adam's owner code (changed 2026-12-16)
]


def _normalise(code: str) -> str:
    return " ".join((code or "").lower().split())


def _hash(code: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", _normalise(code).encode(), salt, ROUNDS).hex()


def make_entry(code: str) -> tuple[str, str]:
    salt = os.urandom(16)
    return salt.hex(), _hash(code, salt)


def check(code: str) -> bool:
    if not _normalise(code):
        return False
    return any(hmac.compare_digest(_hash(code, bytes.fromhex(salt)), digest) for salt, digest in OWNER_CODE_HASHES)


if __name__ == "__main__":
    print(make_entry(" ".join(sys.argv[1:])))
