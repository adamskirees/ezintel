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
