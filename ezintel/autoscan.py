"""Run every business check on a watchlist in one go."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from ezintel import checks

STEPS = ("Back-Door Finder", "Supplier Watchdog", "Scam-Smasher", "Outage Radar")


def scan_company(domain: str) -> list[dict]:
    """Returns one row per check: Company, Check, Level, Result, Findings (list of dicts)."""
    rows = []

    try:
        subs = checks.find_subdomains(domain)
        f = checks.subdomain_findings(subs)
        n_high = sum(1 for r in subs if r["Level"] == "high")
        n_med = sum(1 for r in subs if r["Level"] == "med")
        rows.append(_row(domain, "Back-Door Finder", f,
                         f"{n_high} admin/login style and {n_med} test/dev subdomains out of {len(subs)}"))
    except Exception as e:
        rows.append({"Company": domain, "Check": "Back-Door Finder", "Level": "low",
                     "Result": f"Couldn't read certificate logs ({type(e).__name__})", "Findings": []})

    result = checks.scan_website(domain, include_subdomains=False)
    worst = next((x for x in result.findings if x.level != "ok"), None)
    rows.append(_row(domain, "Supplier Watchdog", result.findings,
                     f"Grade {result.grade}" + (f": {worst.title}" if worst else "")))

    active = [r for r in checks.hunt_lookalikes(domain) if r["Active"]]
    with ThreadPoolExecutor(max_workers=8) as pool:
        reports = list(pool.map(lambda r: checks.inspect_site(r["Lookalike"], domain), active))
    flagged = [r for r in reports if r["level"] in ("high", "med")]
    level = "high" if any(r["level"] == "high" for r in reports) else "med" if flagged else "ok"
    rows.append({"Company": domain, "Check": "Scam-Smasher", "Level": level,
                 "Result": f"{len(active)} live lookalikes, {len(flagged)} suspicious"
                           + (": " + ", ".join(r["domain"] for r in flagged[:4]) if flagged else ""),
                 "Findings": [{"level": r["level"], "title": f"{r['domain']}: {r['verdict']}"} for r in reports]})

    ok, ms = checks.ping(f"https://{domain}")
    level = "high" if not ok else "med" if ms > 3000 else "ok"
    rows.append({"Company": domain, "Check": "Outage Radar", "Level": level,
                 "Result": "Down" if not ok else f"Online, {ms} ms" + (" (slow)" if level == "med" else ""),
                 "Findings": [{"level": level, "title": "Website status", "ms": ms}]})
    return rows


def _row(domain, check, findings, summary):
    levels = [x.level for x in findings]
    level = "high" if "high" in levels else "med" if "med" in levels else "low" if "low" in levels else "ok"
    return {"Company": domain, "Check": check, "Level": level, "Result": summary,
            "Findings": [x.to_dict() for x in findings]}
