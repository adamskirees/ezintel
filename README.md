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

**Personal mode** — Sketchy Checker (links, scam texts and emails, QR codes, fake online shops), personal email leak check, game server status lights, Guess Test, and a Spot the Scam practice game. Pasted texts and uploaded pictures are checked in memory and never saved.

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

## Business subscriptions
Picking **I run a business** shows a subscribe screen: a business name box, a **Subscribe** button and a
**Have a code?** box. Personal tools stay free.

- **Subscribe** opens a Stripe Payment Link, so card details never touch this app. Stripe sends the customer back
  with a checkout id, the app confirms the payment with Stripe, and the customer gets a subscriber pass (a bookmark
  link and a code) to come back later. Each return re-checks that the subscription is still active.
- **Have a code?** accepts free-access codes (`EZINTEL_FREE_CODES`), owner access codes, or a subscriber code.

Setup (Stripe dashboard): create a Product with a recurring Price, create a Payment Link for it, set its
after-payment redirect to `https://YOUR-APP.streamlit.app/?checkout_session={CHECKOUT_SESSION_ID}`, and create a
restricted API key with **read** access to Checkout Sessions, Customers and Subscriptions. Put the link, key, price
label and free codes in Secrets (see `.streamlit/secrets.toml.example`). Test with Stripe's test mode first.

## Owner-only full auto-scan
The sidebar has an **Owner tools** box. Anyone with an access code can unlock **Run full auto-scan**, which runs
Back-Door Finder, Supplier Watchdog, Scam-Smasher and Outage Radar on the whole watchlist and shows one summary table.

To turn it on, add your codes to the app's Secrets (Streamlit Cloud: app menu, **Settings → Secrets**):
```toml
EZINTEL_ACCESS_CODES = ["a-long-code-only-you-know", "another-code-for-a-friend"]
```
Give each person their own code. Delete a code to remove that person's access. Without any codes, the feature stays off.

## Overnight scans (24/7, while your computer is off)
`.github/workflows/overnight-scan.yml` runs the full auto-scan on GitHub every hour, on the companies in
`watchlist.txt`. Results are saved to the `scan-results` branch, and the app shows them under **Owner tools →
Overnight scans** (Sydney time), with a red/yellow trend chart. New red results also go to `ALERT_WEBHOOK_URL`
if you add it as a GitHub secret (repo **Settings → Secrets and variables → Actions**).

- Change the companies: unlock Owner tools and edit the sidebar watchlist (saves once the GitHub key is set up), or edit `watchlist.txt` on GitHub.
- Run one now: **Actions → Overnight scan → Run workflow**.
- Pause it: **Actions → Overnight scan → ⋯ → Disable workflow**, or use the **24/7 scans** switch in Owner tools.

**Setting up the GitHub key** (one time; powers the 24/7 scans switch and the saved watchlist):
1. On GitHub, open your profile picture → **Settings → Developer settings → Personal access tokens →
   Fine-grained tokens → Generate new token**.
2. Name it `ezintel-switch`, pick an expiry (for example 1 year), and under **Repository access** choose
   **Only select repositories → ezintel**.
3. Under **Permissions → Repository permissions**, set **Actions** to **Read and write** and **Contents** to
   **Read and write** (Contents lets the sidebar watchlist save itself). Leave everything else.
4. Click **Generate token** and copy it (it starts with `github_pat_`).
5. In Streamlit, open your app's **⋮ menu → Settings → Secrets**, add this line, and save:
   `GITHUB_TOKEN = "github_pat_..."`
- GitHub pauses schedules in repos with no activity for 60 days; re-enable it in Actions if that happens.

## Daily report (in the app) and optional morning email

When Owner tools are unlocked, **Your daily report** at the top of the page shows a short
green / yellow / red summary of the latest 24/7 scans. No setup needed.

Optional: `.github/workflows/morning-email.yml` can also email it at 7 am Brisbane time (its
schedule is commented out; remove the `#`s to turn it on). To use it, add these in GitHub: **Settings > Secrets and variables >
Actions > New repository secret** (they stay private even though the code is public):

- `EMAIL_TO`: who gets the email (several addresses: separate them with commas)
- `SMTP_USER`: the email account that sends it, e.g. a Gmail address
- `SMTP_PASSWORD`: an **app password** for that account, not its normal password
  (Gmail: Google Account > Security > 2-Step Verification > App passwords. Yahoo: Account security >
  Generate app password)
- `SMTP_HOST` (optional): `smtp.gmail.com` is the default; Yahoo is `smtp.mail.yahoo.com`

Optional: a repository **variable** `EZINTEL_APP_URL` adds an "Open EZIntel" link. To test it, open
Actions > Morning email > Run workflow.

## Deploy on Streamlit Community Cloud
1. Go to https://share.streamlit.io and sign in with GitHub.
2. **Create app** → pick this repo, branch `main`, file `app.py`.
3. Optional: add `ALERT_WEBHOOK_URL` under **Advanced settings → Secrets**.

Scan history is stored in SQLite (`data/ezintel.db`). Streamlit Cloud resets the disk on restart, so history
is temporary there until a hosted database is added.
