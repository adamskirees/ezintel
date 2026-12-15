from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import streamlit as st

from ezintel import checks
from ezintel.alerts import send_alert
from ezintel.storage import record_scan, recent_scans

# 1. PAGE SETUP & BRANDING
st.set_page_config(page_title="EZIntel Threat Intelligence", page_icon="🛡️", layout="wide")

st.title("🛡️ EZIntel: All-in-One Threat Intelligence")
st.caption("100% Passive & Legal Cyber Lookout — Built for Aussie Companies, Gamers & Families.")

# 2. TOP BAR: WATCHLIST & MODE SWITCH
col_search, col_switch = st.columns([2, 1])
with col_search:
    custom_target = st.text_input(
        "Quick Target Domain (or leave blank to use default Watchlist):",
        placeholder="e.g., bondscouriers.com.au or roblox.com",
    )
with col_switch:
    st.write("")
    company_mode = st.toggle("🏢 Company Mode (Off = 🧑 Normal / Gamer Mode)", value=True)

if company_mode:
    st.info("🏢 **Company Mode Active:** Watchlist back-door scans, partner safety grades, leak checks & scam takedowns.")
else:
    st.success("🧑 **Normal / Gamer Mode Active:** Sketchy link checks, personal email leak checks & game server status.")

# Priority radar keeps the worst finding of this session at the top of the page.
if "priority" not in st.session_state:
    st.session_state.priority = None
priority_box = st.empty()


def show_priority():
    if st.session_state.priority:
        priority_box.error(f"🚨 **FIX THIS FIRST:** {st.session_state.priority}")
    else:
        priority_box.markdown("✅ **Fix This First (Priority Radar):** All quiet right now! Run a scan in any tab to rank top risks.")


def raise_priority(message: str, alert_body: str = ""):
    st.session_state.priority = message
    show_priority()
    if send_alert(message, alert_body or message):
        st.toast("📣 Alert sent to your team channel.")


show_priority()
st.divider()


# --- HELPER: PLAIN-ENGLISH TRANSLATOR ---
def plain_english_alert(level, title, what_happened, easy_fix=""):
    if level == "high":
        st.error(f"🚨 **{title}**\n\n* **What happened:** {what_happened}\n* **Easy Fix:** {easy_fix}")
    elif level == "med":
        st.warning(f"⚠️ **{title}**\n\n* **What happened:** {what_happened}\n* **Easy Fix:** {easy_fix}")
    elif level == "low":
        st.info(f"ℹ️ **{title}**\n\n* **What happened:** {what_happened}\n* **Easy Fix:** {easy_fix}")
    else:
        st.success(f"✅ **{title}**\n\n* **Status:** {what_happened}")


def show_findings(findings):
    for f in findings:
        plain_english_alert(f.level, f.title, f.what_happened, f.easy_fix)


DEFAULT_WATCHLIST = ["auspost.com.au", "woolworths.com.au", "bunnings.com.au", "bondscouriers.com.au"]
COMPANY_WATCHLIST = [checks.clean_domain(custom_target)] if custom_target.strip() else DEFAULT_WATCHLIST

# --- SIDEBAR: PAST FINDINGS (public summary of what EZIntel has been doing) ---
with st.sidebar:
    st.header("📊 Recent Activity")
    history = recent_scans(100)
    if history:
        hdf = pd.DataFrame(history)
        c1, c2 = st.columns(2)
        c1.metric("Scans run", len(hdf))
        c2.metric("High-risk alerts", int((hdf["high"] > 0).sum()))
        st.dataframe(
            hdf[["ts", "kind", "target", "grade", "high", "med"]].rename(
                columns={"ts": "When (UTC)", "kind": "Check", "target": "Target", "grade": "Grade",
                         "high": "🔴", "med": "🟡"}),
            hide_index=True, width="stretch",
        )
    else:
        st.write("No scans yet. Results will show here.")
    st.caption("EZIntel only reads public records and makes normal page visits. "
               "Only scan sites you own or are allowed to check.")

# ==============================================================================
# MODE 1: COMPANY MODE (4 TABS)
# ==============================================================================
if company_mode:
    tab1, tab2, tab3, tab4 = st.tabs([
        "🚪 Back-Door Finder",
        "🚚 Supplier Watchdog",
        "🔑 Lost Key Alarm",
        "🔨 Scam-Smasher",
    ])

    # --- TAB 1: BACK-DOOR FINDER ---
    with tab1:
        st.header("🚪 Back-Door Finder (Test-Server Spotter)")
        st.write("Reads public certificate logs (crt.sh) to spot forgotten admin, login and test sites.")
        st.write("**Watchlist:**", ", ".join(COMPANY_WATCHLIST))

        if st.button("🚀 Scan Public Certificate Logs"):
            all_results = []
            for domain in COMPANY_WATCHLIST:
                with st.spinner(f"Reading public certificate log for {domain}..."):
                    try:
                        rows = checks.find_subdomains(domain)
                    except Exception as e:
                        st.error(f"Could not reach public log for {domain}: {e}")
                        continue
                for r in rows:
                    all_results.append({"Company": domain, **r})
                findings = checks.subdomain_findings(rows)
                record_scan("Back-Door Finder", domain, [f.to_dict() for f in findings])

            if all_results:
                df = pd.DataFrame(all_results)
                high_count = int((df["Risk Badge"] == "🔴 High Risk").sum())
                med_count = int((df["Risk Badge"] == "🟡 Medium Risk").sum())
                if high_count:
                    raise_priority(f"Spotted **{high_count} High-Risk** login/admin subdomains in public logs (Back-Door Finder).")
                    plain_english_alert(
                        "high", f"Found {high_count} High-Risk Public Subdomains",
                        "Sensitive-sounding pages (like admin or login portals) showed up in public internet records.",
                        "Ask your IT team to confirm these pages need to be public, use strong passwords and MFA, "
                        "and aren't forgotten test sites.")
                elif med_count:
                    plain_english_alert("med", f"Found {med_count} Test/Dev Subdomains",
                                        "Test sites are often forgotten and left unpatched.",
                                        "Shut down old test sites or restrict them to staff.")
                else:
                    plain_english_alert("ok", "No High-Risk Subdomains Flagged", "Public certificate records look clean!")

                badge_filter = st.multiselect("Show:", ["🔴 High Risk", "🟡 Medium Risk", "🟢 Normal"],
                                              default=["🔴 High Risk", "🟡 Medium Risk"])
                shown = df[df["Risk Badge"].isin(badge_filter)] if badge_filter else df
                st.dataframe(shown, width="stretch", hide_index=True)
                csv = df.to_csv(index=False).encode("utf-8")
                st.download_button("📥 Download Evidence Report (CSV)", csv, "ezintel_backdoor_report.csv", "text/csv")

    # --- TAB 2: SUPPLIER WATCHDOG ---
    with tab2:
        st.header("🚚 Supplier Watchdog & Safety Grade Checker")
        st.write("Checks the padlock certificate, safety headers, HTTPS redirect and email anti-spoofing records.")
        partner_domain = st.text_input("Check a Partner / Delivery Company Website:",
                                       COMPANY_WATCHLIST[0] if custom_target.strip() else "bondscouriers.com.au")
        include_subs = st.checkbox("Also check public certificate logs for risky subdomains", value=False)

        if st.button("🏅 Run Padlock & Safety Grade Check"):
            clean = checks.clean_domain(partner_domain)
            with st.spinner(f"Checking {clean}..."):
                result = checks.scan_website(clean, include_subdomains=include_subs)
            grade = result.grade
            record_scan("Supplier Watchdog", clean, [f.to_dict() for f in result.findings], grade)

            colour = {"A": st.success, "B": st.success, "C": st.warning}.get(grade, st.error)
            colour(f"### 🏆 Safety Report Card for `{clean}`: **GRADE {grade}**")
            c = result.counts
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("🔴 High", c["high"])
            m2.metric("🟡 Medium", c["med"])
            m3.metric("🔵 Low", c["low"])
            m4.metric("Response", f"{result.extra.get('response_ms', '-')} ms")

            if c["high"]:
                top = next(f for f in result.findings if f.level == "high")
                raise_priority(f"Partner `{clean}` scored Grade {grade}: {top.title} (Supplier Watchdog).",
                               f"{top.what_happened}\nFix: {top.easy_fix}")
            show_findings(result.findings)

            if grade == "A":
                st.markdown("---")
                st.subheader("🛡️ Trust Badge Earned!")
                st.code(f"[ 🛡️ EZIntel Passive Check — Grade A ({pd.Timestamp.now():%b %Y}) ]", language="text")

            report = pd.DataFrame([f.to_dict() for f in result.findings])
            st.download_button("📥 Download Report Card (CSV)", report.to_csv(index=False).encode("utf-8"),
                               f"ezintel_{clean}_report.csv", "text/csv")

    # --- TAB 3: LOST KEY ALARM ---
    with tab3:
        st.header("🔑 Lost Key Alarm (Corporate Leaks)")
        st.write("Checks the free XposedOrNot public breach database.")
        corp_email = st.text_input("Check a Company Email Address:", "security@bondscouriers.com.au")
        if st.button("🔎 Scan Breach Records"):
            if "@" not in corp_email:
                st.warning("Enter a full email address first.")
            else:
                try:
                    breaches = checks.check_email_breaches(corp_email)
                except Exception as e:
                    breaches = None
                    st.error(f"Breach database didn't respond, try again shortly ({e}).")
                if breaches is not None:
                    masked = checks.mask_email(corp_email)
                    level = "high" if breaches else "ok"
                    record_scan("Lost Key Alarm", masked,
                                [{"level": level, "title": f"{len(breaches)} breach(es)"}])
                    if breaches:
                        raise_priority(f"`{masked}` appeared in {len(breaches)} public data breach(es) (Lost Key Alarm).")
                        plain_english_alert(
                            "high", f"Email Found in {len(breaches)} Public Breach(es)",
                            f"This address appeared in leaks from: {', '.join(breaches)}.",
                            "Reset this account's password right away and turn on Multi-Factor Authentication (MFA).")
                    else:
                        plain_english_alert("ok", "Zero Public Breaches Found",
                                            "This email did not appear in public breach lists.")

    # --- TAB 4: SCAM-SMASHER ---
    with tab4:
        st.header("🔨 Scam-Smasher (Evil-Twin Hunter & Takedown Writer)")
        st.write("Generates lookalike spellings of each watchlist domain, checks which ones are switched on, "
                 "then visits each live one (scripts off) to judge whether it's the brand, parked, empty or a scam.")
        st.write("**Watchlist:**", ", ".join(COMPANY_WATCHLIST))
        if st.button("🔍 Hunt for Aussie Brand Evil-Twins"):
            level_rank = {"high": 0, "med": 1, "low": 2, "ok": 3}
            flagged = []  # (level, domain, url, verdict) across all brands, for the priority banner
            for brand in COMPANY_WATCHLIST:
                with st.spinner(f"Checking lookalikes of {brand}..."):
                    rows = checks.hunt_lookalikes(brand)
                active = [r for r in rows if r["Active"]]
                with st.spinner(f"Inspecting {len(active)} live lookalike(s) of {brand}..."):
                    with ThreadPoolExecutor(max_workers=8) as pool:
                        reports = list(pool.map(lambda r: checks.inspect_site(r["Lookalike"], brand), active))
                for r, rep in zip(active, reports):
                    rep["ip"] = r["IP"]
                reports.sort(key=lambda x: level_rank.get(x["level"], 9))
                record_scan("Scam-Smasher", brand,
                            [{"level": x["level"], "title": f"{x['domain']}: {x['verdict']}"} for x in reports])

                st.subheader(f"{brand}: {len(active)} live lookalike(s) out of {len(rows)} checked")
                if reports:
                    table = pd.DataFrame([{
                        "Link": x["final_url"] or f"https://{x['domain']}",
                        "Lookalike": x["domain"],
                        "Verdict": x["verdict"],
                        "Page title": x["title"],
                        "Words": x["words"],
                        "Login form": "Yes" if x["has_login_form"] else "",
                        "IP": x["ip"],
                    } for x in reports])
                    st.dataframe(table, width="stretch", hide_index=True,
                                 column_config={"Link": st.column_config.LinkColumn("Open ↗", display_text="Open ↗")})

                for x in reports:
                    url = x["final_url"] or f"https://{x['domain']}"
                    link = f"[{x['domain']}]({url})"
                    details = " ".join(x["reasons"])
                    if x["level"] in ("high", "med"):
                        flagged.append((x["level"], x["domain"], url, x["verdict"]))
                        plain_english_alert(
                            x["level"], f"{x['verdict']}: {x['domain']}",
                            f"{link} (IP {x['ip']}). {details}",
                            "Check it in a safe browser. If it impersonates the brand, send the takedown report below.")
                        st.text_area(f"📋 Takedown Report for {x['domain']}:",
                                     checks.takedown_report(x["domain"], x["ip"], brand)
                                     + f"Page title: {x['title'] or '(none)'}\nFindings: {details}\n",
                                     height=200, key=f"takedown_{x['domain']}")
                    else:
                        st.markdown(f"- {x['verdict']}: {link}. {details}")
                with st.expander(f"All lookalikes checked for {brand}"):
                    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

            if flagged:
                flagged.sort(key=lambda f: level_rank[f[0]])
                links = ", ".join(f"[{d}]({u})" for _, d, u, _ in flagged[:6])
                more = f" and {len(flagged) - 6} more" if len(flagged) > 6 else ""
                raise_priority(
                    f"{len(flagged)} suspicious lookalike domain(s) spotted (Scam-Smasher): {links}{more}. "
                    "⚠️ Open with care: these may be scam sites.",
                    "\n".join(f"- {d} ({v}): {u}" for _, d, u, v in flagged),
                )
            else:
                st.success("All clear! No live lookalike looks suspicious. Parked and empty ones are listed above.")

# ==============================================================================
# MODE 2: NORMAL / GAMER MODE
# ==============================================================================
else:
    g_tab1, g_tab2, g_tab3 = st.tabs([
        "🔨 Sketchy Link & Game Scam Checker",
        "🔑 Was My Email Leaked?",
        "📡 Game Server Status Lights",
    ])

    # --- GAMER TAB 1: FRIEND LINK CHECKER ---
    with g_tab1:
        st.header("🔨 Check Any Sketchy Roblox, Discord, or Text Link")
        sketchy = st.text_input("Paste a weird website name here:", placeholder="e.g., free-robux-claim.com")
        if st.button("🕵️ Scan This Link Now"):
            if not checks.clean_domain(sketchy):
                st.warning("Paste a website name first!")
            else:
                with st.spinner("Checking..."):
                    result = checks.check_sketchy_link(sketchy)
                record_scan("Sketchy Link", result.target, [f.to_dict() for f in result.findings])
                if result.counts["high"]:
                    raise_priority(f"`{result.target}` looks like a brand-new scam site (Link Checker).")
                show_findings(result.findings)

    # --- GAMER TAB 2: PERSONAL EMAIL LEAK CHECK ---
    with g_tab2:
        st.header("🔑 Check If Your Email Was in a Public Data Leak")
        personal_email = st.text_input("Enter your (or a parent's) email:", placeholder="gamer@email.com")
        if st.button("🔎 Check Email Safety"):
            if "@" not in personal_email:
                st.warning("Enter a full email address first.")
            else:
                try:
                    breaches = checks.check_email_breaches(personal_email)
                except Exception:
                    breaches = None
                    st.error("Breach database didn't respond, try again shortly.")
                if breaches:
                    plain_english_alert(
                        "high", f"Heads Up! Found in {len(breaches)} Leak(s)",
                        f"Your email showed up in old hacks from: {', '.join(breaches)}.",
                        "Change your password and turn on Two-Factor Authentication (2FA)!")
                elif breaches == []:
                    plain_english_alert("ok", "All Good! Zero Leaks Found",
                                        "Your email hasn't shown up in any known public leaks.")

    # --- GAMER TAB 3: LIVE GAME STATUS LIGHTS ---
    with g_tab3:
        st.header("📡 Are My Games Down or Is It Just My Wi-Fi?")
        if st.button("🟢 Check Roblox, Fortnite & Discord Now"):
            games = {
                "Roblox": "https://www.roblox.com",
                "Fortnite (Epic Games)": "https://www.epicgames.com",
                "Discord": "https://discord.com",
            }
            for game, url in games.items():
                ok, ms = checks.ping(url)
                if ok:
                    st.success(f"🟢 **{game}:** Online & Responding ({ms} ms)")
                else:
                    st.error(f"🔴 **{game}:** Having Trouble / Slow!")
