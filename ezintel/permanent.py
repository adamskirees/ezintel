"""History that survives app restarts: website and game status checks, kept forever on GitHub.

Streamlit Community Cloud wipes the app's disk whenever it restarts, so the local SQLite
history (storage.py) only lasts a while. This module copies the status checks (Outage
Radar, Game Status and the auto-scan's outage check) into monthly files on the
scan-results branch, e.g. app-history/2026-12.jsonl, one small line per check:

    {"ts": "...", "kind": "Outage Radar", "target": "bunnings.com.au", "level": "ok", "ms": 412}

Only public website status is saved. The repo is public, so personal checks (links,
email addresses) and business security findings are never written here.

Reading needs nothing. Saving needs the same GITHUB_TOKEN as the watchlist
("Contents: Read and write" on this repo); without it, saving is quietly skipped.
"""

from __future__ import annotations

import base64
import json
import threading
from datetime import datetime, timedelta, timezone

import requests

from ezintel import overnight

KINDS = ("Outage Radar", "Game Status", "Auto-scan: Outage Radar")
FOLDER = "app-history"

_pending: list[dict] = []
_lock = threading.Lock()


def keep(kind: str, target: str, ts: str, findings: list[dict]) -> None:
    """Queue a status check to be saved (called by storage.record_scan)."""
    if kind not in KINDS:
        return
    f = findings[0] if findings else {}
    ms = f.get("ms")
    if ms is None and isinstance(f.get("Result"), str):
        import re
        m = re.search(r"(\d+)\s*ms", f["Result"])
        ms = int(m.group(1)) if m else None
    with _lock:
        _pending.append({"ts": ts, "kind": kind, "target": target,
                         "level": f.get("level", "ok"), "ms": ms})


def can_save() -> bool:
    return overnight.can_switch()


def _month_path(month: str) -> str:
    return f"{FOLDER}/{month}.jsonl"


def _append(path: str, lines: list[str]) -> bool:
    """Add lines to a file on the scan-results branch. Retries if someone else saved first."""
    api = f"https://api.github.com/repos/{overnight.REPO}/contents/{path}"
    for _ in range(3):
        try:
            cur = requests.get(api, params={"ref": overnight.RESULTS_BRANCH},
                               headers=overnight._headers(), timeout=10)
            sha, text = None, ""
            if cur.ok:
                body = cur.json()
                sha = body.get("sha")
                text = base64.b64decode(body.get("content", "")).decode()
            elif cur.status_code != 404:
                return False
            new = text + ("" if not text or text.endswith("\n") else "\n") + "\n".join(lines) + "\n"
            put = {"message": f"Save {len(lines)} status check(s) to history", "branch": overnight.RESULTS_BRANCH,
                   "content": base64.b64encode(new.encode()).decode()}
            if sha:
                put["sha"] = sha
            r = requests.put(api, json=put, headers=overnight._headers(), timeout=15)
            if r.status_code in (200, 201):
                return True
            if r.status_code not in (409, 422):  # 409/422: file changed under us, try again
                return False
        except (requests.RequestException, ValueError):
            return False
    return False


def flush() -> bool:
    """Save everything queued. Returns True if something was saved."""
    with _lock:
        rows, _pending[:] = list(_pending), []
    if not rows:
        return False
    if not can_save():
        return False
    by_month: dict[str, list[str]] = {}
    for r in rows:
        by_month.setdefault(r["ts"][:7], []).append(json.dumps(r))
    saved = False
    for month, lines in by_month.items():
        if _append(_month_path(month), lines):
            saved = True
        else:  # put them back so the next run tries again
            with _lock:
                _pending.extend(json.loads(ln) for ln in lines)
    return saved


def load(months: int = 2) -> list[dict]:
    """Saved checks from the last few months, shaped like storage.recent_scans() rows."""
    now = datetime.now(timezone.utc)
    wanted, d = [], now
    for _ in range(months):
        m = d.strftime("%Y-%m")
        if m not in wanted:
            wanted.append(m)
        d = d.replace(day=1) - timedelta(days=1)
    out = []
    for month in reversed(wanted):
        url = f"https://raw.githubusercontent.com/{overnight.REPO}/{overnight.RESULTS_BRANCH}/{_month_path(month)}"
        try:
            r = requests.get(url, timeout=10)
        except requests.RequestException:
            continue
        if not r.ok:
            continue
        for line in r.text.splitlines():
            try:
                x = json.loads(line)
            except ValueError:
                continue
            out.append({"ts": x["ts"], "kind": x["kind"], "target": x["target"],
                        "findings": json.dumps([{"level": x.get("level", "ok"), "ms": x.get("ms")}])})
    return out


def merge(local: list[dict], saved: list[dict]) -> list[dict]:
    """Local and saved checks together, without counting the same check twice."""
    seen = {(s["ts"], s["kind"], s["target"]) for s in local}
    return list(local) + [s for s in saved if (s["ts"], s["kind"], s["target"]) not in seen]
