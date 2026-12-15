from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import streamlit as st

from ezintel import checks
from ezintel.alerts import send_alert
from ezintel.theme import apply_style, footer, header
from ezintel.storage import record_scan, recent_scans

# 1. PAGE SETUP & BRANDING (styling lives in ezintel/theme.py)
st.set_page_config(page_title="EZIntel | Passive Threat Intelligence", page_icon=":material/shield:", layout="wide")
apply_style()
header_slot = st.empty()

# 2. TOP BAR: WATCHLIST & MODE SWITCH
col_search, col_switch = st.columns([2, 1])
with col_search:
    custom_target = st.text_input(
        "Target domain (leave blank to use the default watchlist)",
        placeholder="e.g., bondscouriers.com.au or roblox.com",
    )
with col_switch:
    st.write("")
    company_mode = st.toggle("Company mode", value=True, help="Off switches to Personal mode: link checks, email leak checks and game status.")

if company_mode:
    st.caption("**Company mode:** exposed subdomains, supplier security grades, credential leak checks and brand impersonation monitoring.")
else:
    st.caption("**Personal mode:** suspicious link checks, personal email leak checks and game service status.")

with header_slot.container():
    header("Company mode" if company_mode else "Personal mode")

# Priority radar keeps the worst finding of this session at the top of the page.
if "priority" not in st.session_state:
    st.session_state.priority = None
priority_box = st.empty()


def show_priority():
    if st.session_state.priority:
        priority_box.error(f"**Fix this first:** {st.session_state.priority}", icon=":material/priority_high:")
    else:
        priority_box.info("**Priority radar:** no open issues. Run a check in any tab and the most urgent risk will appear here.", icon=":material/radar:")


def raise_priority(message: str, alert_body: str = ""):
    st.session_state.priority = message
    show_priority()
    if send_alert(message, alert_body or message):
        st.toast("Alert sent to your team channel.", icon=":material/notifications:")


show_priority()
st.divider()


# --- HELPER: PLAIN-ENGLISH TRANSLATOR ---
def plain_english_alert(level, title, what_happened, easy_fix=""):
    if level == "high":
        st.error(f"**{title}**\n\n* **What we found:** {what_happened}\n* **Recommended fix:** {easy_fix}", icon=":material/error:")
    elif level == "med":
        st.warning(f"**{title}**\n\n* **What we found:** {what_happened}\n* **Recommended fix:** {easy_fix}", icon=":material/warning:")
    elif level == "low":
        st.info(f"**{title}**\n\n* **What we found:** {what_happened}\n* **Recommended fix:** {easy_fix}", icon=":material/info:")
    else:
        st.success(f"**{title}**\n\n* **Status:** {what_happened}", icon=":material/check_circle:")


def show_findings(findings):
    for f in findings:
        plain_english_alert(f.level, f.title, f.what_happened, f.easy_fix)


BACKDOOR_GUIDE = """
**First, don't panic. 🙂**

Think of a website like a big school. The main website is the front door. A **subdomain** is
another door into the same school, like `admin.yourschool.com` or `test.yourschool.com`.

When a website gets its padlock (the little lock in your browser), the door's name is written in a
giant public notebook that anyone can read. EZIntel reads that notebook.

**🔴 "High risk" only means the door has an important-sounding name**, like *admin*, *login*, *vpn*
or *backup*. It's like a door with a sign saying "Teachers' Room". It does **not** mean the door is
open or broken. It just means it's worth checking that it's locked.

---

**If it's YOUR website (you own it or look after it):**

1. **Make a list.** Download the report and go through the 🔴 doors one by one.
2. **Ask "do we still use this?"** Old test or backup sites are like a door nobody uses any more.
   If nobody needs it, ask whoever runs your website to close it for good.
3. **Lock the important doors properly.** Admin, login and VPN pages need a strong password
   **plus** a second check, like a code sent to your phone (this is called MFA).
4. **Hide staff-only doors.** If only your team uses a page, it shouldn't be open to the whole
   internet. Your IT person can put it behind a VPN or only let in your office's internet address.
5. **Run the scan again** after fixing things, and once a month after that.

**If it's SOMEONE ELSE'S website (like the example watchlist):**

1. **Look, don't touch.** Don't try to log in, guess passwords or poke at those pages. Reading the
   public notebook is fine. Trying the door handle is not, and can be against the law.
2. **If something looks really wrong, tell them nicely.** Look for a "security" or "contact" page on
   their website, or email their security team. If you can't find anyone, you can report it to the
   Australian Cyber Security Centre at [cyber.gov.au](https://www.cyber.gov.au/report-and-recover/report).

**Not sure? Ask a grown-up or an IT person** to look at the report with you. That's what
the Download button is for.
"""

DEFAULT_WATCHLIST = ["auspost.com.au", "woolworths.com.au", "bunnings.com.au", "bondscouriers.com.au"]
COMPANY_WATCHLIST = [checks.clean_domain(custom_target)] if custom_target.strip() else DEFAULT_WATCHLIST

# --- SIDEBAR: PAST FINDINGS (public summary of what EZIntel has been doing) ---
with st.sidebar:
    st.subheader("Recent activity")
    history = recent_scans(100)
    if history:
        hdf = pd.DataFrame(history)
        c1, c2 = st.columns(2)
        c1.metric("Scans run", len(hdf))
        c2.metric("High-risk alerts", int((hdf["high"] > 0).sum()))
        st.dataframe(
            hdf[["ts", "kind", "target", "grade", "high", "med"]].rename(
                columns={"ts": "When (UTC)", "kind": "Check", "target": "Target", "grade": "Grade",
                         "high": "High", "med": "Medium"}),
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
        ":material/travel_explore: Back-Door Finder",
        ":material/local_shipping: Supplier Watchdog",
        ":material/key: Lost Key Alarm",
        ":material/gpp_bad: Scam-Smasher",
    ])

    # --- TAB 1: BACK-DOOR FINDER ---
    with tab1:
        st.header("Back-Door Finder")
        st.caption("Finds exposed admin, login and test subdomains listed in public certificate transparency logs.")
        st.write("**Watchlist:**", ", ".join(COMPANY_WATCHLIST))

        if st.button("Scan certificate logs", type="primary", icon=":material/search:"):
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

            st.session_state.backdoor_df = pd.DataFrame(all_results) if all_results else None
            if all_results:
                n_high = int((st.session_state.backdoor_df["Risk Badge"] == "🔴 High Risk").sum())
                if n_high:
                    raise_priority(f"Spotted **{n_high} High-Risk** login/admin subdomains in public logs (Back-Door Finder).")

        # Results are kept in session state so the filter below doesn't wipe them.
        df = st.session_state.get("backdoor_df")
        high_count = med_count = 0
        if df is not None:
            high_count = int((df["Risk Badge"] == "🔴 High Risk").sum())
            med_count = int((df["Risk Badge"] == "🟡 Medium Risk").sum())
            if high_count:
                plain_english_alert(
                    "high", f"Found {high_count} High-Risk Public Subdomains",
                    "Sensitive-sounding pages (like admin or login portals) showed up in public internet records. "
                    "This is based on the name only. It doesn't prove anything is broken.",
                    "Read \"What do I do now?\" below.")
            elif med_count:
                plain_english_alert("med", f"Found {med_count} Test/Dev Subdomains",
                                    "Test sites are often forgotten and left unpatched.",
                                    "Read \"What do I do now?\" below.")
            else:
                plain_english_alert("ok", "No High-Risk Subdomains Flagged", "Public certificate records look clean!")

            badge_filter = st.multiselect("Show", ["🔴 High Risk", "🟡 Medium Risk", "🟢 Normal"],
                                          default=["🔴 High Risk", "🟡 Medium Risk"])
            shown = df[df["Risk Badge"].isin(badge_filter)] if badge_filter else df
            st.dataframe(shown, width="stretch", hide_index=True)
            csv = df.to_csv(index=False).encode("utf-8")
            st.download_button("Download report (CSV)", csv, "ezintel_backdoor_report.csv", "text/csv",
                               icon=":material/download:", on_click="ignore")

        with st.expander("What do I do now? (the simple version)", icon=":material/help:",
                         expanded=bool(high_count or med_count)):
            st.markdown(BACKDOOR_GUIDE)

    # --- TAB 2: SUPPLIER WATCHDOG ---
    with tab2:
        st.header("Supplier Watchdog")
        st.caption("Grades a website A to F on its certificate, HTTPS configuration, security headers and email anti-spoofing records.")
        partner_domain = st.text_input("Website to assess",
                                       COMPANY_WATCHLIST[0] if custom_target.strip() else "bondscouriers.com.au")
        include_subs = st.checkbox("Also check public certificate logs for risky subdomains", value=False)

        if st.button("Run security grade", type="primary", icon=":material/verified_user:"):
            clean = checks.clean_domain(partner_domain)
            with st.spinner(f"Checking {clean}..."):
                result = checks.scan_website(clean, include_subdomains=include_subs)
            grade = result.grade
            record_scan("Supplier Watchdog", clean, [f.to_dict() for f in result.findings], grade)

            colour = {"A": st.success, "B": st.success, "C": st.warning}.get(grade, st.error)
            colour(f"### Security grade for `{clean}`: **{grade}**")
            c = result.counts
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("High", c["high"])
            m2.metric("Medium", c["med"])
            m3.metric("Low", c["low"])
            m4.metric("Response", f"{result.extra.get('response_ms', '-')} ms")

            if c["high"]:
                top = next(f for f in result.findings if f.level == "high")
                raise_priority(f"Partner `{clean}` scored Grade {grade}: {top.title} (Supplier Watchdog).",
                               f"{top.what_happened}\nFix: {top.easy_fix}")
            show_findings(result.findings)

            if grade == "A":
                st.markdown("---")
                st.subheader("Shareable result")
                st.code(f"EZIntel passive security check: Grade A ({pd.Timestamp.now():%b %Y})", language="text")
                st.caption("Reflects automated passive checks on the date shown. It is not a security certification.")

            report = pd.DataFrame([f.to_dict() for f in result.findings])
            st.download_button("Download report (CSV)", report.to_csv(index=False).encode("utf-8"), file_name=f"ezintel_{clean}_report.csv", mime="text/csv",
                               icon=":material/download:", on_click="ignore")

    # --- TAB 3: LOST KEY ALARM ---
    with tab3:
        st.header("Lost Key Alarm")
        st.caption("Checks whether a company email address appears in known public data breaches (XposedOrNot).")
        corp_email = st.text_input("Company email address", "security@bondscouriers.com.au")
        if st.button("Check breach records", type="primary", icon=":material/search:"):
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
        st.header("Scam-Smasher")
        st.caption("Detects lookalike domains impersonating your brand, reviews each live one, and drafts takedown requests.")
        st.write("**Watchlist:**", ", ".join(COMPANY_WATCHLIST))
        if st.button("Find lookalike domains", type="primary", icon=":material/search:"):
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
                        st.text_area(f"Takedown request for {x['domain']}",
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
                    "Open with care: these may be malicious.",
                    "\n".join(f"- {d} ({v}): {u}" for _, d, u, v in flagged),
                )
            else:
                st.success("All clear! No live lookalike looks suspicious. Parked and empty ones are listed above.")

# ==============================================================================
# MODE 2: NORMAL / GAMER MODE
# ==============================================================================
else:
    g_tab1, g_tab2, g_tab3 = st.tabs([
        ":material/link: Link Checker",
        ":material/mail_lock: Email Leak Check",
        ":material/sports_esports: Game Status",
    ])

    # --- GAMER TAB 1: FRIEND LINK CHECKER ---
    with g_tab1:
        st.header("Link Checker")
        st.caption("Check a suspicious link from a game, Discord or text message before you open it.")
        sketchy = st.text_input("Website or link", placeholder="e.g., free-robux-claim.com")
        if st.button("Check link", type="primary", icon=":material/search:"):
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
        st.header("Email Leak Check")
        st.caption("See whether your email address appears in a known public data breach.")
        personal_email = st.text_input("Email address", placeholder="name@example.com")
        if st.button("Check email", type="primary", icon=":material/search:"):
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
        st.header("Game Status")
        st.caption("Is it the game or your connection? Check whether major game services are responding.")
        if st.button("Check services", type="primary", icon=":material/wifi:"):
            games = {
                "Roblox": "https://www.roblox.com",
                "Fortnite (Epic Games)": "https://www.epicgames.com",
                "Discord": "https://discord.com",
            }
            for game, url in games.items():
                ok, ms = checks.ping(url)
                if ok:
                    st.success(f"**{game}:** online, responded in {ms} ms", icon=":material/check_circle:")
                else:
                    st.error(f"**{game}:** not responding or very slow", icon=":material/error:")

footer()
