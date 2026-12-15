"""Scan history kept in a small SQLite file, so the public page can show past findings.

Note: on Streamlit Community Cloud the disk is reset when the app restarts or
redeploys. For history that lasts, point EZINTEL_DB at a persistent path or
swap this module for a hosted database.
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone

DB_PATH = os.environ.get("EZINTEL_DB", os.path.join(os.path.dirname(__file__), "..", "data", "ezintel.db"))


def _conn() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.execute(
        """CREATE TABLE IF NOT EXISTS scans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            kind TEXT NOT NULL,
            target TEXT NOT NULL,
            grade TEXT,
            high INTEGER DEFAULT 0,
            med INTEGER DEFAULT 0,
            low INTEGER DEFAULT 0,
            summary TEXT,
            findings TEXT
        )"""
    )
    return c


def record_scan(kind: str, target: str, findings: list[dict], grade: str = "", summary: str = "") -> None:
    counts = {"high": 0, "med": 0, "low": 0}
    for f in findings:
        if f.get("level") in counts:
            counts[f["level"]] += 1
    with _conn() as c:
        c.execute(
            "INSERT INTO scans (ts, kind, target, grade, high, med, low, summary, findings) VALUES (?,?,?,?,?,?,?,?,?)",
            (datetime.now(timezone.utc).isoformat(timespec="seconds"), kind, target, grade,
             counts["high"], counts["med"], counts["low"], summary, json.dumps(findings)),
        )


def recent_scans(limit: int = 200) -> list[dict]:
    with _conn() as c:
        c.row_factory = sqlite3.Row
        rows = c.execute("SELECT * FROM scans ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]
