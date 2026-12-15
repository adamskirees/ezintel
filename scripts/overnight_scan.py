"""Run the full auto-scan on watchlist.txt and save the results.

Used by the GitHub Actions schedule (.github/workflows/overnight-scan.yml), so scans
keep running while nobody has the app open. Usage:

    python scripts/overnight_scan.py RESULTS_DIR
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from ezintel import autoscan  # noqa: E402
from ezintel.alerts import send_alert  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
MAX_HISTORY = 1000


def read_watchlist(out_dir: str = "") -> list[str]:
    # The list saved from the app lives next to the results; otherwise use the one in the repo.
    saved = os.path.join(out_dir, "watchlist.txt") if out_dir else ""
    path = saved if saved and os.path.exists(saved) else os.path.join(ROOT, "watchlist.txt")
    with open(path) as f:
        lines = [ln.strip() for ln in f]
    return [ln for ln in lines if ln and not ln.startswith("#")][:20]


def main(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    latest_path = os.path.join(out_dir, "latest.json")
    previous = {}
    if os.path.exists(latest_path):
        with open(latest_path) as f:
            previous = json.load(f)
    prev_red = {(r["Company"], r["Check"]) for r in previous.get("rows", []) if r["Level"] == "high"}

    started = datetime.now(timezone.utc)
    rows = []
    for company in read_watchlist(out_dir):
        print(f"Scanning {company}...", flush=True)
        try:
            rows += autoscan.scan_company(company)
        except Exception as e:  # one broken site shouldn't stop the rest
            rows.append({"Company": company, "Check": "Auto-scan", "Level": "low",
                         "Result": f"Scan failed: {type(e).__name__}", "Findings": []})

    # Also log whether the popular games are up, for the game crash history.
    from ezintel import checks
    from ezintel.games import GAMES, POPULAR
    for name, (ok, ms) in zip(POPULAR, checks.ping_many([GAMES[n] for n in POPULAR])):
        level = "high" if not ok else "med" if ms > 3000 else "ok"
        rows.append({"Company": name, "Check": "Game Status", "Level": level,
                     "Result": "Down" if not ok else f"Online, {ms} ms", "Findings": []})

    result = {
        "ran_at": started.isoformat(timespec="seconds"),
        "took_seconds": round((datetime.now(timezone.utc) - started).total_seconds()),
        "rows": rows,
    }
    with open(latest_path, "w") as f:
        json.dump(result, f, indent=1)

    # Short history line per run, for the "what happened overnight" view.
    summary = {"ran_at": result["ran_at"],
               "red": sum(r["Level"] == "high" for r in rows),
               "yellow": sum(r["Level"] == "med" for r in rows),
               "rows": [{k: r[k] for k in ("Company", "Check", "Level", "Result")} for r in rows]}
    hist_path = os.path.join(out_dir, "history.jsonl")
    lines = []
    if os.path.exists(hist_path):
        with open(hist_path) as f:
            lines = f.read().splitlines()
    lines = (lines + [json.dumps(summary)])[-MAX_HISTORY:]
    with open(hist_path, "w") as f:
        f.write("\n".join(lines) + "\n")
    # Forever archive: one file per month (history.jsonl above only keeps the latest runs).
    archive_dir = os.path.join(out_dir, "history")
    os.makedirs(archive_dir, exist_ok=True)
    with open(os.path.join(archive_dir, f"{result['ran_at'][:7]}.jsonl"), "a") as f:
        f.write(json.dumps(summary) + "\n")

    new_red = [r for r in rows if r["Level"] == "high" and (r["Company"], r["Check"]) not in prev_red]
    if new_red:
        send_alert(f"Overnight scan found {len(new_red)} new red-dot result(s)",
                   "\n".join(f"- {r['Company']} / {r['Check']}: {r['Result']}" for r in new_red))
    print(f"Done: {len(rows)} results, {summary['red']} red, {len(new_red)} new red.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results")
