"""Read the results saved by the scheduled GitHub scan (scan-results branch)."""

from __future__ import annotations

import json
import os

import requests

DEFAULT_BASE = "https://raw.githubusercontent.com/adamskirees/ezintel/scan-results"
ACTIONS_URL = "https://github.com/adamskirees/ezintel/actions/workflows/overnight-scan.yml"


def _base() -> str:
    try:
        import streamlit as st
        url = st.secrets.get("EZINTEL_RESULTS_URL")
        if url:
            return url.rstrip("/")
    except Exception:
        pass
    return os.environ.get("EZINTEL_RESULTS_URL", DEFAULT_BASE).rstrip("/")


def load_latest() -> dict | None:
    try:
        r = requests.get(f"{_base()}/latest.json", timeout=10)
        return r.json() if r.ok else None
    except (requests.RequestException, ValueError):
        return None


def load_history() -> list[dict]:
    try:
        r = requests.get(f"{_base()}/history.jsonl", timeout=10)
        if not r.ok:
            return []
        return [json.loads(line) for line in r.text.splitlines() if line.strip()]
    except (requests.RequestException, ValueError):
        return []


# ---------------------------------------------------------------------------
# Turning the 24/7 schedule on and off (GitHub's enable/disable workflow API).
# Needs GITHUB_TOKEN in Streamlit secrets: a fine-grained token for this repo
# with "Actions: Read and write". Without it the app can only show the state.
# ---------------------------------------------------------------------------

REPO = "adamskirees/ezintel"
WORKFLOW = "overnight-scan.yml"


def _token() -> str | None:
    try:
        import streamlit as st
        tok = st.secrets.get("GITHUB_TOKEN")
        if tok:
            return tok
    except Exception:
        pass
    return os.environ.get("EZINTEL_GITHUB_TOKEN")


def can_switch() -> bool:
    return bool(_token())


def _headers() -> dict:
    h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if _token():
        h["Authorization"] = f"Bearer {_token()}"
    return h


def schedule_on() -> bool | None:
    """True if the 24/7 schedule is on, False if off, None if we couldn't tell."""
    try:
        r = requests.get(f"https://api.github.com/repos/{REPO}/actions/workflows/{WORKFLOW}",
                         headers=_headers(), timeout=10)
        if not r.ok:
            return None
        return r.json().get("state") == "active"
    except (requests.RequestException, ValueError):
        return None


def set_schedule(on: bool) -> tuple[bool, str]:
    """Turn the schedule on or off. Returns (worked, message)."""
    if not _token():
        return False, "No GitHub token set up yet."
    action = "enable" if on else "disable"
    try:
        r = requests.put(f"https://api.github.com/repos/{REPO}/actions/workflows/{WORKFLOW}/{action}",
                         headers=_headers(), timeout=10)
    except requests.RequestException as e:
        return False, f"Couldn't reach GitHub ({type(e).__name__})."
    if r.status_code == 204:
        return True, "24/7 scans are now " + ("on." if on else "off.")
    if r.status_code in (401, 403, 404):
        return False, "GitHub said no. The token may have expired or be missing 'Actions: Read and write'."
    return False, f"GitHub answered with error {r.status_code}."
