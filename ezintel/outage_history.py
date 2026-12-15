"""Outage history for Outage Radar: response times over time, spike detection and a calendar.

History comes from two places: the 24/7 scans (saved on GitHub) and checks run in
this app (the local scan history). Only the status and response time are used.
"""

from __future__ import annotations

import json
import re
import statistics
from datetime import datetime, timedelta, timezone
from html import escape
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Australia/Sydney")
_MS = re.compile(r"(\d+)\s*ms")
COLOURS = {"high": "#D93025", "med": "#D4A000", "ok": "#1E8E3E"}
RANK = {"ok": 0, "med": 1, "high": 2}


def collect(overnight_history: list[dict], local_scans: list[dict]) -> list[dict]:
    """All known outage checks as {company, at (UTC datetime), level, ms}."""
    out = []
    for run in overnight_history:
        at = datetime.fromisoformat(run["ran_at"])
        for r in run.get("rows", []):
            if r.get("Check") not in ("Outage Radar", "Game Status"):
                continue
            m = _MS.search(r.get("Result", ""))
            out.append({"company": r["Company"], "at": at, "level": r["Level"],
                        "ms": int(m.group(1)) if m else None})
    for s in local_scans:
        if s.get("kind") not in ("Outage Radar", "Auto-scan: Outage Radar", "Game Status"):
            continue
        try:
            f = (json.loads(s.get("findings") or "[]") or [{}])[0]
        except ValueError:
            continue
        out.append({"company": s["target"], "at": datetime.fromisoformat(s["ts"]),
                    "level": f.get("level", "ok"), "ms": f.get("ms")})
    out.sort(key=lambda x: x["at"])
    return out


def detect_spike(ms: int | None, past_ms: list[int]) -> tuple[bool, int | None]:
    """A spike is a response at least 3x slower than normal and over a second slower.

    'Normal' is the median of earlier response times (needs at least 3). Returns (spike?, normal ms).
    """
    past = [p for p in past_ms if p]
    if ms is None or len(past) < 3:
        return False, (int(statistics.median(past)) if past else None)
    normal = statistics.median(past)
    return (ms >= 3 * normal and ms - normal >= 1000), int(normal)


def past_spikes(history: list[dict], days: int = 7) -> list[dict]:
    """Spikes in the last few days, each checked against the readings before it."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    found, by_company = [], {}
    for h in history:
        prev = by_company.setdefault(h["company"], [])
        if h["at"] >= since:
            spike, normal = detect_spike(h["ms"], prev[-20:])
            if spike:
                found.append({**h, "normal": normal})
        if h["ms"]:
            prev.append(h["ms"])
    return found


def calendar_html(history: list[dict], companies: list[str], days: int = 28) -> str:
    """One row per company, one square per day (Sydney time), coloured by that day's worst status."""
    today = datetime.now(TZ).date()
    dates = [today - timedelta(days=i) for i in range(days - 1, -1, -1)]
    worst: dict[tuple[str, object], str] = {}
    for h in history:
        key = (h["company"], h["at"].astimezone(TZ).date())
        lvl = h["level"] if h["level"] in RANK else "ok"
        if key not in worst or RANK[lvl] > RANK[worst[key]]:
            worst[key] = lvl
    head = "".join(f'<th title="{d:%a %d %b}">{d:%d}</th>' for d in dates)
    rows = []
    for c in companies:
        cells = []
        for d in dates:
            lvl = worst.get((c, d))
            colour = COLOURS.get(lvl, "#E5EAF1")
            label = {"high": "down at least once", "med": "slow at least once", "ok": "up all day"}.get(lvl, "no checks")
            cells.append(f'<td><span class="ez-day" style="background:{colour}" title="{escape(c)} {d:%a %d %b}: {label}"></span></td>')
        rows.append(f'<tr><th class="ez-co">{escape(c)}</th>{"".join(cells)}</tr>')
    month = f"{dates[0]:%d %b} to {dates[-1]:%d %b}"
    return ('<div class="ez-cal"><div class="ez-cal-title">' + escape(month) + '</div><table>'
            f'<tr><th></th>{head}</tr>{"".join(rows)}</table></div>')


def response_series(history: list[dict], names: list[str], days: int = 7):
    """Response times over the last few days, one column per site (for a line graph)."""
    import pandas as pd

    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = [{"Time": h["at"].astimezone(TZ), "Site": h["company"], "ms": h["ms"]}
            for h in history if h["company"] in names and h["ms"] and h["at"] >= since]
    if not rows:
        return None
    df = pd.DataFrame(rows).pivot_table(index="Time", columns="Site", values="ms", aggfunc="max")
    return df.sort_index()


def crash_patterns(history: list[dict], names: list[str], days: int = 28):
    """Counts of crashed (down) and slow checks per day and per weekday, for spotting patterns."""
    import pandas as pd

    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = [{"Day": h["at"].astimezone(TZ).date(), "Weekday": h["at"].astimezone(TZ).strftime("%a"),
             "Crashed": int(h["level"] == "high"), "Slow": int(h["level"] == "med")}
            for h in history if h["company"] in names and h["at"] >= since]
    if not rows:
        return None, None
    df = pd.DataFrame(rows)
    per_day = df.groupby("Day")[["Crashed", "Slow"]].sum()
    order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    per_weekday = df.groupby("Weekday")[["Crashed", "Slow"]].sum().reindex(order, fill_value=0)
    per_weekday.index = pd.CategoricalIndex(per_weekday.index, categories=order, ordered=True)
    return per_day, per_weekday
