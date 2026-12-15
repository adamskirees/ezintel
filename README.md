# 🛡️ EZIntel — Passive Threat Intelligence

A Streamlit app that checks websites for common security weak spots using **passive, legal checks only**
(public certificate logs, DNS, WHOIS, public breach lists, and one normal page visit). It never probes,
brute-forces or attacks a site. Only scan sites you own or are allowed to check.

## Modes and tabs

**Business mode** (switch "I run a business" on)
1. **🚪 Back-Door Finder** — reads public certificate logs (crt.sh) for forgotten admin, login and test subdomains.
2. **🚚 Supplier Watchdog** — grades a site A–F on its padlock certificate, HTTPS redirect, safety headers,
   version leaks, cookie flags and SPF/DMARC email anti-spoofing.
3. **🔑 Lost Key Alarm** — checks a company email against the free XposedOrNot breach database.
4. **🔨 Scam-Smasher** — generates lookalike spellings of watchlist brands, checks which are live, visits each live one (scripts off) to judge whether it is the brand, parked, empty or likely phishing, and writes a takedown request. Suspicious ones are linked in the "Fix This First" banner.
5. **Outage Radar** — checks whether watchlist companies (and any you add) are online, slow or down, with response times and a picture of each site.

**Personal mode** — sketchy link checker (domain age + scam bait words), personal email leak check, game server status lights.

Every tab that finds websites shows picture cards of them. The server downloads a screenshot from WordPress mShots (or thum.io as a backup), so your browser never loads a risky site.

The sidebar shows recent scans and high-risk alerts. Email addresses are masked in history.

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
pytest -q
```

## Alerts
High-risk findings go to the "Fix This First" banner and, if `ALERT_WEBHOOK_URL` is set in Streamlit secrets,
to a Discord/Slack/Teams webhook. See `.streamlit/secrets.toml.example`.

## Owner-only full auto-scan
The sidebar has an **Owner tools** box. Anyone with an access code can unlock **Run full auto-scan**, which runs
Back-Door Finder, Supplier Watchdog, Scam-Smasher and Outage Radar on the whole watchlist and shows one summary table.

To turn it on, add your codes to the app's Secrets (Streamlit Cloud: app menu, **Settings → Secrets**):
```toml
EZINTEL_ACCESS_CODES = ["a-long-code-only-you-know", "another-code-for-a-friend"]
```
Give each person their own code. Delete a code to remove that person's access. Without any codes, the feature stays off.

## Overnight scans (24/7, while your computer is off)
`.github/workflows/overnight-scan.yml` runs the full auto-scan on GitHub every 3 hours, on the companies in
`watchlist.txt`. Results are saved to the `scan-results` branch, and the app shows them under **Owner tools →
Overnight scans** (Sydney time), with a red/yellow trend chart. New red results also go to `ALERT_WEBHOOK_URL`
if you add it as a GitHub secret (repo **Settings → Secrets and variables → Actions**).

- Change the companies: edit `watchlist.txt` on GitHub.
- Run one now: **Actions → Overnight scan → Run workflow**.
- Pause it: **Actions → Overnight scan → ⋯ → Disable workflow**.
- GitHub pauses schedules in repos with no activity for 60 days; re-enable it in Actions if that happens.

## Deploy on Streamlit Community Cloud
1. Go to https://share.streamlit.io and sign in with GitHub.
2. **Create app** → pick this repo, branch `main`, file `app.py`.
3. Optional: add `ALERT_WEBHOOK_URL` under **Advanced settings → Secrets**.

Scan history is stored in SQLite (`data/ezintel.db`). Streamlit Cloud resets the disk on restart, so history
is temporary there until a hosted database is added.
