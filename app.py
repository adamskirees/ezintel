from concurrent.futures import ThreadPoolExecutor

import re
import time

import pandas as pd
import streamlit as st

from ezintel import checks
from ezintel import access, autoscan, billing, overnight
from ezintel import games as games_db
from ezintel import guess_test
from ezintel import guides
from ezintel import outage_history
from ezintel.alerts import send_alert
from ezintel.theme import DOT, apply_style, asset, mode_icon, dot, dot_table, footer, header, legend
from ezintel.storage import record_scan, recent_scans
from ezintel import permanent, quiz, remember, verify
from ezintel import sketchy as sketchy_mod

# 1. PAGE SETUP & BRANDING (styling lives in ezintel/theme.py)
remember.restore()  # bring back results and sign-ins after a page refresh
_mode_now = ("business" if st.session_state.get("business") else "personal") if st.session_state.get("mode_chosen") else "welcome"
st.set_page_config(page_title="EZIntel | Passive Threat Intelligence", page_icon=mode_icon(_mode_now), layout="wide")
st.logo(mode_icon(_mode_now), size="large")
apply_style()
header_slot = st.empty()


def code_box(label: str, key: str, placeholder: str = "Enter code", help: str | None = None,
             collapsed: bool = False) -> str:
    """A code box shown as dots, with an eye button to show or hide what's typed.

    It's a plain text box (dots come from CSS) so browsers don't offer to make up a password.
    """
    show_key = f"{key}_show"
    box, eye = st.columns([5, 1], vertical_alignment="bottom", gap="small")
    code = box.text_input(label, key=key, placeholder=placeholder, autocomplete="off", help=help,
                          label_visibility="collapsed" if collapsed else "visible")
    showing = st.session_state.get(show_key, False)
    if eye.button("", key=f"{key}_eye", icon=":material/visibility:" if showing else ":material/visibility_off:",
                  help="Hide the code" if showing else "Show the code", width="stretch"):
        st.session_state[show_key] = not showing
        st.rerun()
    if showing:
        st.markdown(f"<style>.st-key-{key} input {{-webkit-text-security: none !important;}}</style>",
                    unsafe_allow_html=True)
    return code



# 1b. BACK FROM STRIPE: Stripe sends paying customers back with ?checkout_session=cs_...
if "checkout_session" in st.query_params:
    paid = billing.verify_checkout(st.query_params["checkout_session"])
    st.query_params.clear()
    if paid:
        st.session_state.update(biz_access="subscribed", biz_email=paid["email"],
                                biz_name=st.session_state.get("biz_name") or paid["business"] or "Your business",
                                business=True, mode_chosen=True, new_subscriber=True)
        if paid["email"]:
            st.query_params["pass"] = billing.make_pass(paid["email"])
        st.toast("Thanks for subscribing! Business tools are unlocked.", icon=":material/celebration:")
    else:
        st.session_state.checkout_failed = True

# 1c. RETURNING SUBSCRIBER: a bookmarked link carries ?pass=EZ-...
if "pass" in st.query_params and not st.session_state.get("biz_access"):
    email = billing.check_pass(st.query_params["pass"])
    if email:
        st.session_state.update(biz_access="subscribed", biz_email=email, business=True, mode_chosen=True,
                                biz_name=st.session_state.get("biz_name") or "Your business")

# 2. WELCOME: ask once whether the visitor is here for themselves or a business.
def _choose_mode(business: bool):
    st.session_state.business = business
    st.session_state.mode_chosen = True


if not st.session_state.get("mode_chosen"):
    with header_slot.container():
        header("Welcome")
    logo_col, intro_col = st.columns([1, 3], vertical_alignment="center")
    logo_col.image(asset("logo.png"), width=220)
    intro_col.markdown("### Welcome to EZIntel")
    intro_col.write("EZIntel checks websites, links and email addresses for common security problems, using only "
                    "public information. To show you the right tools, tell us:")
    st.markdown("#### Are you here for yourself or a business?")
    me, biz = st.columns(2)
    with me.container(border=True):
        st.image(asset("icon_personal.png"), width=72)
        st.markdown("**For myself**")
        st.caption("Check a sketchy link, see if your email was in a data leak, or find out if a game is down.")
        st.button("I'm here for myself", on_click=_choose_mode, args=(False,), type="primary",
                  width="stretch", key="welcome_me")
    with biz.container(border=True):
        st.image(asset("icon_business.png"), width=72)
        st.markdown("**For a business**")
        st.caption("Check your company's websites, suppliers, leaked staff emails, scam lookalike sites and outages.")
        st.button("I run a business", on_click=_choose_mode, args=(True,), type="primary",
                  width="stretch", key="welcome_biz")
    st.caption("You can switch any time with the \"I run a business\" switch at the top of the page.")
    footer()
    st.stop()

# 3. TOP BAR: MODE SWITCH (and watchlist target for businesses)
col_search, col_switch = st.columns([2, 1])
with col_switch:
    st.write("")
    company_mode = st.toggle("I run a business", key="business",
                             help="On: tools for checking a company's websites. Off: tools for you and your family.")
custom_target = ""
with col_search:
    if company_mode:
        custom_target = st.text_input(
            "Your company's website (leave blank to use the example watchlist)",
            placeholder="e.g., yourcompany.com.au", key="custom_target",
        )

if company_mode:
    st.caption("**Business tools:** exposed subdomains, supplier security grades, staff email leak checks, "
               "scam lookalike sites and outages.")
else:
    st.caption("**Personal tools:** check sketchy links, texts, QR codes and shops, email leaks, game status, password strength, and practise spotting scams.")

with header_slot.container():
    _vt = verify.site(custom_target) if company_mode and custom_target.strip() else ""
    header((st.session_state.get("biz_name") or "Business mode") if company_mode else "Personal mode",
           "business" if company_mode else "personal",
           badge=f"✓ Verified owner of {_vt}" if _vt in st.session_state.get("verified", {}) else "")

if company_mode and st.session_state.pop("new_subscriber", False) and "pass" in st.query_params:
    st.success("**You're subscribed!** Bookmark this page now: the link has your subscriber pass in it, so you can "
               "come back without paying again. Or save this subscriber code somewhere safe:",
               icon=":material/bookmark:")
    st.code(st.query_params["pass"], language="text")

# 3b. BUSINESS SUBSCRIPTION: business tools need a subscription or a free code.
if company_mode and not st.session_state.get("biz_access"):
    st.markdown("### Set up EZIntel for your business")
    if st.session_state.pop("checkout_failed", False):
        st.error("We couldn't confirm that payment. If you were charged, please wait a minute and reload, "
                 "and contact us with the email you paid with.", icon=":material/error:")
    biz_name = st.text_input("Your business name", key="biz_name_input", placeholder="e.g. Smith & Co Plumbing",
                             max_chars=80)
    plan, other = st.columns([3, 2])
    with plan.container(border=True):
        label = billing.price_label()
        st.markdown(f"#### :material/workspace_premium: EZIntel Business" + (f" &nbsp; {label}" if label else ""))
        st.markdown("- All 5 business tools: Back-Door Finder, Supplier Watchdog, Lost Key Alarm, "
                    "Scam-Smasher and Outage Radar\n- Downloadable reports and plain-English fix guides\n"
                    "- Cancel any time")
        if not billing.payment_link():
            st.button("Subscribe", type="primary", disabled=True, width="stretch",
                      help="Payments aren't set up yet.")
            st.caption("Subscriptions are coming soon. Have a code? Use the box on the right.")
        elif not biz_name.strip():
            st.button("Subscribe", type="primary", disabled=True, width="stretch")
            st.caption("Type your business name above to continue.")
        else:
            st.link_button("Subscribe" + (f" for {label}" if label else ""), billing.checkout_url(biz_name),
                           type="primary", icon=":material/credit_card:", width="stretch")
            st.caption("You'll pay on Stripe's secure page, then come straight back here. "
                       "EZIntel never sees your card details.")
            st.session_state.biz_name = biz_name.strip()
    with other:
        with st.container(border=True):
            st.markdown("**Have a code?**")
            st.caption("A free-access code, or the subscriber code you got after paying.")
            if True:
                code = code_box("Code", "gate_code", collapsed=True)
                if st.button("Apply code", width="stretch"):
                    tries = st.session_state.get("code_fails", 0)
                    if tries >= 5:
                        st.error("Too many wrong tries. Reload the page to try again.")
                    elif not biz_name.strip():
                        st.warning("Type your business name first.")
                    elif code.strip().startswith("EZ-") and billing.check_pass(code):
                        st.session_state.update(biz_access="subscribed", biz_email=billing.check_pass(code),
                                                biz_name=biz_name.strip(), code_fails=0)
                        st.query_params["pass"] = code.strip()
                        st.rerun()
                    elif billing.check_free_code(code):
                        st.session_state.update(biz_access="code", biz_name=biz_name.strip(), code_fails=0)
                        if access.check_code(code):  # the owner's code also opens Owner tools
                            st.session_state.unlocked = True
                        st.rerun()
                    else:
                        st.session_state.code_fails = tries + 1
                        st.error("That code didn't work.")
        if billing.payments_ready():
            st.caption("**Already subscribed?** Open the bookmark you saved after paying, or paste your "
                       "subscriber code in the box above.")
    st.caption("Just here for yourself? Turn off \"I run a business\" at the top. Personal tools are free.")
    footer()
    st.stop()

# PROVE IT'S YOUR WEBSITE: the business shows it's in charge of the site it typed in.
def _verify_site(domain: str):
    how = verify.check(domain)
    if how:
        st.session_state.setdefault("verified", {})[domain] = how
        st.session_state.verify_msg = ("ok", f"**You proved it!** We found your code ({how}). "
                                             f"You're now a **Verified owner** of {domain}.")
    else:
        st.session_state.verify_msg = ("no", "We couldn't find your code yet. Check you copied it exactly. "
                                             "A DNS record can take up to an hour to show up, so try again later.")


if company_mode:
    _site = verify.site(custom_target) if custom_target.strip() else ""
    _verified = st.session_state.setdefault("verified", {})
    if not _site:
        st.caption(":material/verified_user: Type your company's website in the box at the top to **prove it's "
                   "yours** and get a Verified owner badge.")
    elif _site in _verified:
        st.session_state.pop("verify_msg", None)
        st.success(f"**Verified owner:** you proved you're in charge of **{_site}** (we found your code as a "
                   f"{_verified[_site]}).", icon=":material/verified_user:")
    else:
        msg = st.session_state.pop("verify_msg", None)
        with st.expander(f"Prove {_site} is your website", icon=":material/verified_user:",
                         expanded=bool(msg)):
            st.markdown(
                "**Why?** Anyone can type any website into EZIntel. Proving it's yours shows you're really in "
                "charge of it, and you get a **Verified owner** badge at the top.\n\n"
                "**How?** It's like a secret handshake. We give you a code. You (or whoever looks after your "
                "website) put the code on your website. Then we look for it. Only the real owner can put it "
                "there. Pick **one** of these ways:")
            way_dns, way_file, way_tag = st.tabs(["Add a DNS record", "Upload a small file", "Add a page tag"])
            with way_dns:
                st.markdown("Best if you can log in to where you bought your website name (like GoDaddy, "
                            "Crazy Domains or VentraIP). Add a **TXT** record to your website name with this value:")
                st.code(verify.txt_record(_site), language="text")
                st.caption("Leave the 'name' or 'host' part as @ (or empty). It can take up to an hour to work.")
            with way_file:
                st.markdown(f"Make a text file called **ezintel-verify.txt** with just this code in it:")
                st.code(verify.code_for(_site), language="text")
                st.markdown(f"Put it on your website so it opens at `https://{_site}{verify.FILE_PATH}`")
            with way_tag:
                st.markdown("Add this line inside the `<head>` part of your home page:")
                st.code(verify.meta_tag(_site), language="html")
                st.caption("On Wix, Squarespace or WordPress, look for 'custom code' or 'header code' in settings.")
            st.button("Check now", icon=":material/search:", type="primary", on_click=_verify_site,
                      args=(_site,), key="verify_check")
            if msg:
                (st.success if msg[0] == "ok" else st.warning)(msg[1])
            st.caption("Checking is just a normal look-up of your website, the same as any visitor. "
                       "You can take the code off again afterwards, but then you'll need to prove it again "
                       "next time.")

# Priority radar keeps the worst finding of this session at the top of the page.
if "priority" not in st.session_state:
    st.session_state.priority = None
priority_box = st.empty()


def _dismiss_priority():
    st.session_state.priority = None
    st.session_state.priority_dismissed = True


def show_priority():
    # Drawn into the same placeholder each time; the counter keeps button keys unique in one run.
    st.session_state.priority_draws = st.session_state.get("priority_draws", 0) + 1
    with priority_box.container():
        if st.session_state.priority:
            banner, button = st.columns([6, 1], vertical_alignment="center")
            banner.error(f"**Fix this first:** {st.session_state.priority}", icon=":material/priority_high:")
            button.button("It's alright", icon=":material/check:", on_click=_dismiss_priority,
                          help="Dismiss this warning. It will come back if a new check finds something.",
                          key=f"dismiss_priority_{st.session_state.priority_draws}", width="stretch")
        elif st.session_state.pop("priority_dismissed", False):
            st.success("**Dismissed.** The warning is hidden. Run a check again any time.", icon=":material/check_circle:")
        else:
            st.info("**Priority radar:** no open issues. Run a check in any tab and the most urgent risk will appear here.",
                    icon=":material/radar:")


def raise_priority(message: str, alert_body: str = ""):
    st.session_state.priority = message
    show_priority()
    if send_alert(message, alert_body or message):
        st.toast("Alert sent to your team channel.", icon=":material/notifications:")


show_priority()
st.divider()


# --- HELPER: PLAIN-ENGLISH TRANSLATOR ---
def plain_english_alert(level, title, what_happened, easy_fix=""):
    title = f"{dot(level)} {title}"
    if level == "high":
        st.error(f"**{title}**\n\n* **What we found:** {what_happened}\n* **Recommended fix:** {easy_fix}", icon=":material/error:")
    elif level == "med":
        st.warning(f"**{title}**\n\n* **What we found:** {what_happened}\n* **Recommended fix:** {easy_fix}", icon=":material/warning:")
    elif level == "low":
        st.info(f"**{title}**\n\n* **What we found:** {what_happened}\n* **Recommended fix:** {easy_fix}", icon=":material/info:")
    else:
        st.success(f"**{title}**\n\n* **Status:** {what_happened}", icon=":material/check_circle:")


@st.dialog("Website picture", width="large")
def picture_dialog(domain: str, url: str):
    """Fetch a picture of one website on request (server-side, so the site is never opened)."""
    st.markdown(f"**{domain}**")
    with st.spinner("Taking a picture. This can take up to 30 seconds..."):
        img = checks.fetch_screenshot(url, fresh=True)
    if img:
        st.image(img, width="stretch")
        st.caption("Taken by a screenshot service, so you never visited the site yourself.")
    else:
        st.info("Still no picture. The website might block screenshots, only work inside the company, or have "
                "nothing to show. That's often a good sign for staff-only pages.", icon=":material/image_not_supported:")


@st.dialog("Zoom in", width="large")
def zoom_dialog(domain: str, url: str, img: bytes):
    """Big view of a website picture with a zoom slider and left/right, up/down position."""
    import io

    from PIL import Image

    st.markdown(f"**{domain}**")
    zoom = st.select_slider("Zoom", options=[1, 1.5, 2, 3, 4], value=1, format_func=lambda z: f"{z}x")
    im = Image.open(io.BytesIO(img))
    if zoom > 1:
        c1, c2 = st.columns(2)
        x = c1.slider("Move left ↔ right", 0, 100, 50, format="%d%%")
        y = c2.slider("Move up ↕ down", 0, 100, 0, format="%d%%")
        w, h = im.size
        cw, ch = int(w / zoom), int(h / zoom)
        left = int((w - cw) * x / 100)
        top = int((h - ch) * y / 100)
        im = im.crop((left, top, left + cw, top + ch))
    st.image(im, width="stretch")
    st.caption(f"[Open {domain} in a new tab]({url}) only if you trust it.")


def show_previews(sites: list[tuple], warm: bool = True, intro: str = "", zoom: bool = False):
    """sites: (domain, url, label[, level]). Shows a picture card for each website.

    The pictures are taken by a screenshot service and downloaded by the server,
    so the visitor's browser never loads the site itself. `warm` is kept for
    compatibility and ignored. `zoom` adds a Zoom in button on each card; only use it
    where the results stay on screen after a rerun (kept in session state).
    """
    if not sites:
        return
    st.markdown("**Website previews.** " + (intro or "What each site looks like right now. Pictures are taken "
                "by a screenshot service, so you never visit the site yourself. Hover a picture and click "
                ":material/fullscreen: to make it bigger."))
    with st.spinner(f"Taking pictures of {len(sites)} website(s). This can take up to 30 seconds..."):
        shots = checks.fetch_screenshots([x[1] for x in sites])
    per_row = 4
    for i in range(0, len(sites), per_row):
        cols = st.columns(per_row)
        for col, x in zip(cols, sites[i:i + per_row]):
            domain, url, label = x[0], x[1], x[2]
            level = x[3] if len(x) > 3 else "low"
            with col.container(border=True):
                img = shots.get(url)
                shown_ok = False
                if img:
                    try:
                        st.image(img, width="stretch")
                        shown_ok = True
                        if zoom and st.button("Zoom in", key=f"zoom_{url}", icon=":material/zoom_in:",
                                              width="stretch"):
                            zoom_dialog(domain, url, img)
                    except Exception:
                        pass  # a broken picture shouldn't break the page
                if not shown_ok:
                    st.caption(":material/image_not_supported: No picture yet. The site may be "
                               "blocking screenshots, or have nothing to show.")
                    if st.button("Try to get a picture", key=f"retry_{url}", icon=":material/refresh:",
                                 width="stretch"):
                        picture_dialog(domain, url)
                tag = x[4] if len(x) > 4 else ""
                if tag:  # the same words as the table's "Why the dot" column
                    st.markdown(f"{dot(level)[:-2]}● **{tag}**]")
                    st.markdown(f"[{domain}]({url})")
                else:
                    st.markdown(f"{dot(level)} [{domain}]({url})")
                st.caption(label)  # e.g. the company, or what's there


@st.cache_data(ttl=300, show_spinner=False)
def load_overnight():
    return overnight.load_latest()


@st.cache_data(ttl=120, show_spinner=False)
def overnight_state():
    return overnight.schedule_on()


@st.cache_data(ttl=300, show_spinner=False)
def load_overnight_history():
    return overnight.load_history()


@st.cache_data(ttl=3600, show_spinner=False)
def security_contacts_cached(domain: str) -> list[str]:
    return checks.security_contacts(domain)


@st.cache_data(ttl=300, show_spinner=False)
def load_saved_checks():
    return permanent.load()


def all_status_checks(limit: int = 3000) -> list[dict]:
    """Status checks from this app run plus the ones saved forever on GitHub."""
    return permanent.merge(recent_scans(limit), load_saved_checks())


def show_guide(text: str, expanded: bool = False):
    with st.expander(guides.TITLE, icon=":material/help:", expanded=expanded):
        st.markdown(text)


def monitor_section(targets: dict[str, str], kind: str, noun: str):
    """Sudden spike detector (live line graph) and outage history calendar, for stores or games.

    targets: name -> URL. kind: the history label ("Outage Radar" or "Game Status"). noun: "store" or "game".
    """
    names = list(targets)
    if not names:
        return
    history = outage_history.collect(load_overnight_history(), all_status_checks())

    # --- SUDDEN SPIKE DETECTOR ---
    st.subheader(":material/monitoring: Sudden spike detector")
    st.caption(f"Pings each {noun}'s website over and over and draws the response times on a line graph. A sudden "
               "jump (at least 3 times slower than normal, and over a second slower) is a lag spike, which is often "
               "a warning sign before a big crash.")
    watch_key = f"watch_{kind}"
    if st.button("Watch for lag spikes (30 seconds)", icon=":material/play_arrow:", key=f"watchbtn_{kind}"):
        chart_slot, status = st.empty(), st.empty()
        rows, spikes = [], []
        past = {n: [h["ms"] for h in history if h["company"] == n and h["ms"]][-20:] for n in names}
        rounds, gap = 10, 3
        for i in range(rounds):
            status.caption(f"Pinging... round {i + 1} of {rounds}")
            now = pd.Timestamp.now(tz=outage_history.TZ)
            results = checks.ping_many(list(targets.values()))
            for n, (ok, ms) in zip(names, results):
                spike, normal = outage_history.detect_spike(ms, past[n])
                if spike:
                    spikes.append({"Site": n, "ms": ms, "normal": normal, "at": now})
                if ms:
                    past[n].append(ms)
                rows.append({"Time": now, "Site": n, "ms": ms if ok else None})
            df = pd.DataFrame(rows).pivot_table(index="Time", columns="Site", values="ms", aggfunc="max")
            chart_slot.line_chart(df, y_label="Response time (ms)")
            if i < rounds - 1:
                time.sleep(gap)
        status.empty()
        # Save one reading per site (the slowest) to the crash history.
        last = pd.DataFrame(rows)
        for n in names:
            vals = last[last["Site"] == n]["ms"].dropna()
            level = "high" if vals.empty else "med" if vals.max() > 3000 else "ok"
            record_scan(kind, n, [{"level": level, "title": "Website status",
                                   "ms": None if vals.empty else int(vals.max())}])
        st.session_state[watch_key] = {"df": df, "spikes": spikes}
        if spikes:
            raise_priority(f"{dot('med')} Lag spike on " + ", ".join(sorted({x['Site'] for x in spikes}))
                           + f" ({kind}).")
        st.rerun()
    watch = st.session_state.get(watch_key)
    if watch:
        st.line_chart(watch["df"], y_label="Response time (ms)")
        if watch["spikes"]:
            for x in watch["spikes"]:
                st.warning(f"{dot('med')} **{x['Site']}** spiked to **{x['ms']} ms** at {x['at']:%-I:%M:%S %p} "
                           f"(normally about {x['normal']} ms).", icon=":material/bolt:")
        else:
            st.success(f"{dot('ok')} No sudden lag spikes while watching.", icon=":material/check_circle:")

    series = outage_history.response_series(history, names)
    if series is not None and len(series) > 1:
        st.caption("Response times over the last 7 days (from your checks and the 24/7 scans):")
        st.line_chart(series, y_label="Response time (ms)")
    recent = [p for p in outage_history.past_spikes(history) if p["company"] in names]
    for p in recent[-6:][::-1]:
        st.markdown(f"{dot('med')} **{p['company']}** spiked to {p['ms']} ms (normally {p['normal']} ms) on "
                    f"{p['at'].astimezone(outage_history.TZ):%a %d %b, %-I:%M %p}")
    show_guide(guides.SPIKE, expanded=bool((watch and watch["spikes"]) or recent))

    # --- OUTAGE HISTORY CALENDAR ---
    st.subheader(":material/calendar_month: Outage history calendar")
    st.caption(f"A memory log of which days each {noun} crashed or went slow, so you can spot patterns over time. "
               "Each square is one day (Sydney time); hover it for details.")
    st.markdown(outage_history.calendar_html(history, names), unsafe_allow_html=True)
    st.caption(f"**Key:** {dot('ok')} up all day &nbsp;&nbsp; {dot('med')} slow at least once &nbsp;&nbsp; "
               f"{dot('high')} crashed at least once &nbsp;&nbsp; :gray[{DOT}] no checks that day")
    per_day, per_weekday = outage_history.crash_patterns(history, names)
    if per_day is not None and (per_day.values.sum() > 0):
        st.markdown("**Crash patterns**")
        c1, c2 = st.columns(2)
        c1.caption("Problems per day (last 4 weeks)")
        c1.bar_chart(per_day, color=["#D93025", "#D4A000"], stack=True)
        c2.caption("Which day of the week has the most problems")
        c2.bar_chart(per_weekday, color=["#D93025", "#D4A000"], stack=True)
        worst = per_weekday.sum(axis=1)
        if worst.max() > 0:
            st.caption(f"Most problems happen on **{worst.idxmax()}s** so far.")
    elif history:
        st.caption(f"{dot('ok')} No crashes or slowdowns logged in the last 4 weeks.")
    else:
        st.caption("Nothing logged yet. Every check, and the 24/7 scans, add to this log.")
    show_guide(guides.CALENDAR, expanded=bool(per_day is not None and per_day.values.sum() > 0))


def show_findings(findings):
    for f in findings:
        plain_english_alert(f.level, f.title, f.what_happened, f.easy_fix)


DEFAULT_WATCHLIST = ["auspost.com.au", "woolworths.com.au", "bunnings.com.au", "bondscouriers.com.au"]
MAX_WATCHLIST = 20
if "watchlist" not in st.session_state:
    st.session_state.watchlist = list(DEFAULT_WATCHLIST)
# The owner gets their saved watchlist (the one the 24/7 scans use), loaded once after unlocking.
if st.session_state.get("unlocked") and not st.session_state.get("wl_loaded"):
    saved = overnight.load_watchlist()
    if saved:
        st.session_state.watchlist = saved[:20]
    st.session_state.wl_loaded = True


def _persist(ok_msg: str):
    """Owner with a GitHub key: save the list for good. Everyone else: keep it for this visit."""
    if st.session_state.get("unlocked") and overnight.can_switch():
        worked, msg = overnight.save_watchlist(st.session_state.watchlist)
        st.session_state.wl_msg = ("success", f"{ok_msg} {msg}") if worked else ("error", f"{ok_msg} But: {msg}")
    else:
        st.session_state.wl_msg = ("success", ok_msg)


def _add_company():
    raw = st.session_state.get("wl_new", "")
    if not raw.strip():
        return  # nothing typed (or already added when the box lost focus)
    d = checks.clean_domain(raw)
    wl = st.session_state.watchlist
    if not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]{2,}", d):
        st.session_state.wl_msg = ("error", "That doesn't look like a website. Try something like example.com.au")
    elif d in wl:
        st.session_state.wl_msg = ("info", f"{d} is already on your watchlist.")
    elif len(wl) >= MAX_WATCHLIST:
        st.session_state.wl_msg = ("error", f"The watchlist can hold up to {MAX_WATCHLIST} companies.")
    else:
        wl.append(d)
        _persist(f"Added {d}.")
    st.session_state.wl_new = ""


def _remove_company(d):
    st.session_state.watchlist = [x for x in st.session_state.watchlist if x != d]
    _persist(f"Removed {d}.")


def _reset_watchlist():
    st.session_state.watchlist = list(DEFAULT_WATCHLIST)
    _persist("Watchlist reset to the examples.")


def _toggle_watchlist_panel():
    st.session_state.wl_open = not st.session_state.get("wl_open", True)


COMPANY_WATCHLIST = ([checks.clean_domain(custom_target)] if custom_target.strip()
                     else list(st.session_state.watchlist) or list(DEFAULT_WATCHLIST))

# --- SIDEBAR: PAST FINDINGS (public summary of what EZIntel has been doing) ---
with st.sidebar:
    # --- WATCHLIST EDITOR (business mode): add and remove companies; one tap hides or shows it ---
    if company_mode:
        wl_open = st.session_state.get("wl_open", True)
        st.button("Hide watchlist" if wl_open else f"Show watchlist ({len(st.session_state.watchlist)})",
                  icon=":material/visibility_off:" if wl_open else ":material/list:",
                  on_click=_toggle_watchlist_panel, width="stretch", key="wl_toggle")
        if wl_open:
            with st.container(border=True):
                st.markdown("**:material/list: Your watchlist**")
                if custom_target.strip():
                    st.caption("You typed a website at the top, so the tabs are checking that one for now. "
                               "Clear that box to use this list.")
                for d in list(st.session_state.watchlist):
                    name_col, x_col = st.columns([5, 1], vertical_alignment="center")
                    name_col.markdown(f"`{d}`")
                    x_col.button("", icon=":material/close:", key=f"wl_rm_{d}", help=f"Remove {d}",
                                 on_click=_remove_company, args=(d,))
                if not st.session_state.watchlist:
                    st.caption("Empty. The examples are used until you add a company.")
                add_col, btn_col = st.columns([5, 2], vertical_alignment="bottom")
                add_col.text_input("Add a company website", key="wl_new", placeholder="example.com.au",
                                   label_visibility="collapsed", on_change=_add_company)
                btn_col.button("Add", on_click=_add_company, width="stretch", key="wl_add")
                msg = st.session_state.pop("wl_msg", None)
                if msg:
                    getattr(st, msg[0])(msg[1])
                st.button("Reset to examples", on_click=_reset_watchlist, key="wl_reset", type="tertiary")
                if st.session_state.get("unlocked") and overnight.can_switch():
                    st.caption(f":material/cloud_done: Saved automatically and used by the 24/7 scans. "
                               f"Up to {MAX_WATCHLIST} companies.")
                elif st.session_state.get("unlocked"):
                    st.caption(f"Up to {MAX_WATCHLIST} companies. Changes last for this visit only, until the "
                               "GitHub key is added (see README). Then they save and feed the 24/7 scans.")
                else:
                    st.caption(f"Up to {MAX_WATCHLIST} companies, kept for this visit.")
        st.divider()

    st.subheader("Recent activity")
    history = recent_scans(100)
    if history:
        hdf = pd.DataFrame(history)
        c1, c2 = st.columns(2)
        c1.metric("Scans run", len(hdf))
        c2.metric(f"{dot('high')} alerts", int((hdf["high"] > 0).sum()))
        hdf["Level"] = ["high" if h else "med" if m else "low" if lo else "ok"
                        for h, m, lo in zip(hdf["high"], hdf["med"], hdf["low"])]
        words = {"high": "Fix first", "med": "Check soon", "low": "Small thing", "ok": "All good"}
        hdf["What"] = [f"{words[lv]}: {k} ({t})" for lv, k, t in zip(hdf["Level"], hdf["kind"], hdf["target"])]
        styled, order = dot_table(hdf[["Level", "What", "ts", "grade"]].rename(
            columns={"ts": "When (UTC)", "grade": "Grade"}), dot_col="Result", text_col="What")
        st.dataframe(styled, column_order=order, hide_index=True, width="stretch")
        legend()
    else:
        st.write("No scans yet. Results will show here.")
    if st.session_state.get("biz_access"):
        st.divider()
        plan = "Subscribed" if st.session_state.biz_access == "subscribed" else "Free code"
        st.caption(f":material/business: **{st.session_state.get('biz_name') or 'Your business'}** · {plan}")
        if st.button("Sign out of business tools", icon=":material/logout:", width="stretch"):
            for k in ("biz_access", "biz_email", "biz_name"):
                st.session_state.pop(k, None)
            st.query_params.clear()
            st.session_state.business = False
            st.rerun()

    st.divider()
    st.subheader("Owner tools")
    if st.session_state.get("unlocked"):
        # --- 24/7 overnight scans: a real on/off switch for the GitHub schedule ---
        state = overnight_state()
        if overnight.can_switch() and state is not None:
            want = st.toggle("24/7 scans", value=state,
                             help="Turns the every-hour GitHub scans on or off, even when the app is closed.")
            if want != state:
                worked, msg = overnight.set_schedule(want)
                overnight_state.clear()
                (st.success if worked else st.error)(msg)
                if worked:
                    st.rerun()
        else:
            label = {True: "on", False: "off", None: "unknown"}[state]
            st.toggle("24/7 scans", value=bool(state), disabled=True,
                      help="Add GITHUB_TOKEN to the app's Secrets to use this switch (see README).")
            st.caption(f"24/7 scans are **{label}**. To use this switch, the app needs a GitHub key "
                       f"(see the steps in the README). Until then, [turn it on or off on GitHub]"
                       f"({overnight.ACTIONS_URL}) with the **⋯** button.")
        st.toggle("Show auto-scan panels", key="show_autoscan",
                  help="Shows Full auto-scan and Overnight scans at the top of the page. Turn off to save space.")
        st.caption("Unlocked. " + ("The panels are at the top of the page." if st.session_state.get("show_autoscan")
                                   else "Turn on the switch above to see the auto-scan."))
        if permanent.can_save():
            st.caption(":material/save: Website and game status history is being **saved forever**.")
        else:
            st.caption(":material/save: Website and game status history isn't saved forever yet. It starts once "
                       "the GitHub key is added (the same key as the 24/7 switch).")
        if st.button("Lock again", icon=":material/lock:", width="stretch"):
            st.session_state.unlocked = False
            st.rerun()
    elif not access.is_configured():
        st.caption(":material/lock: Auto-scan is switched off. To turn it on, add `EZINTEL_ACCESS_CODES` "
                   "to the app's Secrets (see the README).")
    else:
        if True:
            code = code_box("Access code", "owner_code",
                            help="Only people given a code by the owner can run the auto-scan.")
            if st.button("Unlock", icon=":material/key:", width="stretch"):
                fails = st.session_state.get("unlock_fails", 0)
                if fails >= 5:
                    st.error("Too many wrong tries. Reload the page to try again.")
                elif access.check_code(code):
                    st.session_state.unlocked = True
                    st.session_state.unlock_fails = 0
                    st.rerun()
                else:
                    st.session_state.unlock_fails = fails + 1
                    st.error("That code didn't work.")

    st.caption("EZIntel only reads public records and makes normal page visits. "
               "Only scan sites you own or are allowed to check.")

# --- OWNER-ONLY AUTO-SCAN (needs an access code from the sidebar) ---
BIZ_TABS = [":material/travel_explore: Back-Door Finder", ":material/local_shipping: Supplier Watchdog",
            ":material/key: Lost Key Alarm", ":material/gpp_bad: Scam-Smasher", ":material/monitor_heart: Outage Radar"]
GAME_TABS = [":material/policy: Sketchy Checker", ":material/mail_lock: Email Leak Check",
             ":material/sports_esports: Game Status", ":material/psychology: Guess Test",
             ":material/quiz: Spot the Scam"]


def auto_run(check: str) -> bool:
    """True once if the daily report sent the owner here to run this check."""
    if st.session_state.get("auto_run") == check:
        del st.session_state["auto_run"]
        return True
    return False


# --- DAILY REPORT (owner): the morning summary, right here instead of by email ---
def _go_to_check(check: str, company: str):
    """Jump from the daily report to the right tab, for that company, and run the check."""
    if check == "Game Status":
        st.session_state.business = False
        st.session_state.game_tabs = GAME_TABS[2]
    else:
        st.session_state.business = True
        st.session_state.biz_access = st.session_state.get("biz_access") or "code"  # the owner gets in free
        st.session_state.custom_target = company
        st.session_state.biz_tabs = next(t for t in BIZ_TABS if t.endswith(check))
    st.session_state.auto_run = check
    st.session_state.jump_count = st.session_state.get("jump_count", 0) + 1
    st.session_state.jump_now = True
    st.session_state.report_seen = True



if st.session_state.get("unlocked"):
    from datetime import datetime as _dt
    from zoneinfo import ZoneInfo as _Zone

    from ezintel import morning

    _hour = _dt.now(_Zone("Australia/Brisbane")).hour
    _greet = "Good morning!" if _hour < 12 else "Good afternoon!" if _hour < 18 else "Good evening!"
    _subject, _text, _html = morning.build(load_overnight(), load_overnight_history(), greeting=_greet)
    _headline = _subject.split(": ", 1)[-1]
    with st.expander(f"Your daily report: {_headline}", icon=":material/wb_sunny:",
                     expanded=not st.session_state.get("report_seen")):
        _red = [r for r in ((load_overnight() or {}).get("rows") or []) if r.get("Level") == "high"]
        if _red:
            st.markdown("**:red[●] Fix this first** (click one to go straight to it):")
            for _i, _r in enumerate(_red):
                st.button(f":red[●] **Fix this first:** {_r['Check']} for {_r['Company']}",
                          key=f"report_go_{_i}", on_click=_go_to_check, args=(_r["Check"], _r["Company"]),
                          icon=":material/arrow_forward:")
        st.markdown(_html, unsafe_allow_html=True)
        st.caption("Made from the 24/7 scans. It updates after every scan, so check it each morning.")
        if st.button("Got it, fold it away", key="report_seen_btn", icon=":material/check:"):
            st.session_state.report_seen = True
            st.rerun()

if st.session_state.get("unlocked") and st.session_state.get("show_autoscan"):
    with st.container(border=True):
        st.subheader(":material/bolt: Full auto-scan")
        st.caption("Runs every business check (Back-Door Finder, Supplier Watchdog, Scam-Smasher and Outage Radar) "
                   "on the whole watchlist in one go. Takes about a minute per company.")
        st.write("**Watchlist:**", ", ".join(COMPANY_WATCHLIST))
        if st.button("Run full auto-scan", type="primary", icon=":material/play_arrow:"):
            all_rows = []
            bar = st.progress(0.0, text="Starting...")
            for i, company in enumerate(COMPANY_WATCHLIST):
                bar.progress(i / len(COMPANY_WATCHLIST), text=f"Scanning {company} ({i + 1} of {len(COMPANY_WATCHLIST)})...")
                rows = autoscan.scan_company(company)
                for r in rows:
                    record_scan(f"Auto-scan: {r['Check']}", company, r["Findings"])
                all_rows += rows
            bar.progress(1.0, text="Done!")
            st.session_state.autoscan = all_rows
            red = [r for r in all_rows if r["Level"] == "high"]
            if red:
                raise_priority(f"{dot('high')} Auto-scan found {len(red)} red-dot result(s): "
                               + "; ".join(f"{r['Company']} ({r['Check']})" for r in red[:5]),
                               "\n".join(f"- {r['Company']} / {r['Check']}: {r['Result']}" for r in red))
        rows = st.session_state.get("autoscan")
        if rows:
            df = pd.DataFrame([{k: v for k, v in r.items() if k != "Findings"} for r in rows])
            order_rank = {"high": 0, "med": 1, "low": 2, "ok": 3}
            df = df.sort_values("Level", key=lambda c: c.map(order_rank), kind="stable")
            styled, order = dot_table(df)
            st.dataframe(styled, column_order=order, hide_index=True, width="stretch")
            legend()
            st.download_button("Download auto-scan report (CSV)", df.to_csv(index=False).encode("utf-8"),
                               "ezintel_autoscan.csv", "text/csv", icon=":material/download:", on_click="ignore")
            st.caption("Open the matching tab below for full details on any result.")

    with st.container(border=True):
        st.subheader(":material/bedtime: Overnight scans")
        st.caption("GitHub runs the full auto-scan every hour, day and night, even when your computer is off. "
                   "Check here in the morning. The companies come from `watchlist.txt` in the GitHub repo.")
        latest = load_overnight()
        if not latest:
            st.info("No overnight results yet. The first scheduled scan will appear here after it runs. "
                    f"You can also start one now: [open GitHub Actions]({overnight.ACTIONS_URL}) and click "
                    "**Run workflow**.", icon=":material/schedule:")
        else:
            from zoneinfo import ZoneInfo

            ran = pd.Timestamp(latest["ran_at"])
            local = ran.tz_convert(ZoneInfo("Australia/Sydney"))
            ago = pd.Timestamp.now(tz="UTC") - ran
            hours = int(ago.total_seconds() // 3600)
            mins = int(ago.total_seconds() % 3600 // 60)
            rows = latest.get("rows", [])
            n_red = sum(r["Level"] == "high" for r in rows)
            n_yellow = sum(r["Level"] == "med" for r in rows)
            c1, c2, c3 = st.columns(3)
            c1.metric("Last scan", f"{local:%a %d %b, %-I:%M %p}", f"{hours}h {mins}m ago", delta_color="off")
            c2.metric(f"{dot('high')} results", n_red)
            c3.metric(f"{dot('med')} results", n_yellow)
            if hours >= 7:
                st.warning("The last scan was a while ago. GitHub may have paused the schedule. "
                           f"[Check GitHub Actions]({overnight.ACTIONS_URL}).", icon=":material/warning:")
            if rows:
                df = pd.DataFrame([{k: r[k] for k in ("Level", "Company", "Check", "Result")} for r in rows])
                rank = {"high": 0, "med": 1, "low": 2, "ok": 3}
                df = df.sort_values("Level", key=lambda c: c.map(rank), kind="stable")
                styled, order = dot_table(df)
                st.dataframe(styled, column_order=order, hide_index=True, width="stretch")
                legend()
            history = load_overnight_history()
            if len(history) > 1:
                trend = pd.DataFrame([{"Scan time": pd.Timestamp(h["ran_at"]).tz_convert(ZoneInfo("Australia/Sydney")),
                                       "Red": h["red"], "Yellow": h["yellow"]} for h in history[-56:]])
                st.caption("Red and yellow results over the last week of scans")
                st.line_chart(trend.set_index("Scan time"), color=["#D93025", "#D4A000"])
            st.caption(f"Times are Sydney time. [Run a scan now or pause the schedule on GitHub]({overnight.ACTIONS_URL}).")

# ==============================================================================
# MODE 1: COMPANY MODE (5 TABS)
# ==============================================================================
if company_mode:
    st.html('<div id="ez-tabs-anchor"></div>')
    tab1, tab2, tab3, tab4, tab5 = st.tabs(BIZ_TABS, key="biz_tabs", on_change="rerun")

    # --- TAB 1: BACK-DOOR FINDER ---
    with tab1:
        st.header("Back-Door Finder")
        st.caption("Finds admin, login and test subdomains listed in public certificate logs, then visits each one "
                   "once (like a normal visitor) to see which are **still running** and could be used by scammers.")
        st.write("**Watchlist:**", ", ".join(COMPANY_WATCHLIST))
        live_limit = st.select_slider("How many subdomains to visit per company", [20, 40, 60, 100], value=60,
                                      help="Risky-sounding names are visited first. More takes longer.")

        if st.button("Scan certificate logs", type="primary", icon=":material/search:") or auto_run("Back-Door Finder"):
            all_results = []
            for domain in COMPANY_WATCHLIST:
                with st.spinner(f"Reading public certificate log for {domain}..."):
                    try:
                        rows = checks.find_subdomains(domain)
                    except Exception as e:
                        st.error(f"Could not reach public log for {domain}: {e}")
                        continue
                # Visit the riskiest-sounding names first and find out which are still running.
                order = {"high": 0, "med": 1, "low": 2, "ok": 3}
                rows.sort(key=lambda r: order.get(r["Level"], 3))
                todo = rows[:live_limit]
                with st.spinner(f"Visiting {len(todo)} of {len(rows)} subdomains of {domain} to see which are "
                                "still running..."):
                    live = checks.check_subdomains_live([r["Subdomain"] for r in todo], domain)
                for r, lv in zip(todo, live):
                    all_results.append({"Company": domain, "Level": lv["Level"], "Subdomain": r["Subdomain"],
                                        "Status": lv["Status"], "What's there": lv["What's there"],
                                        "Live": lv["Live"], "Name sounds": r["Level"],
                                        "Logged Date": r["Logged Date"]})
                for r in rows[live_limit:]:
                    all_results.append({"Company": domain, "Level": "ok", "Subdomain": r["Subdomain"],
                                        "Status": "Not visited", "What's there": "", "Live": False,
                                        "Name sounds": r["Level"], "Logged Date": r["Logged Date"]})
                live_risky = [x for x in all_results if x["Company"] == domain and x["Live"]
                              and x["Level"] in ("high", "med")]
                findings = [checks.Finding(x["Level"], f"{x['Subdomain']}: {x['Status']}", x["What's there"],
                                           category="subdomains") for x in live_risky] or \
                           [checks.Finding("ok", "No risky subdomains still running", "", category="subdomains")]
                record_scan("Back-Door Finder", domain, [f.to_dict() for f in findings])

            bdf = pd.DataFrame(all_results) if all_results else None
            if bdf is not None:
                rank = {"high": 0, "med": 1, "low": 2, "ok": 3}
                bdf = bdf.sort_values(by=["Live", "Level"], key=lambda c: c.map(rank) if c.name == "Level"
                                      else ~c.astype(bool), kind="stable").reset_index(drop=True)
            st.session_state.backdoor_df = bdf
            st.session_state.backdoor_warm = True
            if bdf is not None:
                n_high = int(((bdf["Level"] == "high") & bdf["Live"]).sum())
                if n_high:
                    raise_priority(f"{dot('high')} **{n_high}** risky subdomain(s) are still running and could be "
                                   "used by scammers (Back-Door Finder).")

        # Results are kept in session state so the filter below doesn't wipe them.
        df = st.session_state.get("backdoor_df")
        high_count = med_count = 0
        if df is not None and "Live" not in df.columns:  # results from before this update
            df = st.session_state.backdoor_df = None
        if df is not None:
            live_df = df[df["Live"]]
            high_count = int((live_df["Level"] == "high").sum())
            med_count = int((live_df["Level"] == "med").sum())
            dead = int((~df["Live"] & (df["Status"] != "Not visited")).sum())
            if high_count:
                plain_english_alert(
                    "high", f"{high_count} risky subdomain(s) are still running",
                    "These are live right now: login or admin pages anyone can reach, or addresses a scammer "
                    "could take over. They're at the top of the list.",
                    "Read \"What do I do now?\" below.")
            elif med_count:
                plain_english_alert("med", f"{med_count} test or locked subdomain(s) are still running",
                                    "Test sites are often forgotten and left unpatched.",
                                    "Read \"What do I do now?\" below.")
            else:
                plain_english_alert("ok", "No risky subdomains are still running",
                                    "Everything risky-sounding we visited is gone, locked away or just an error page.")
            st.caption(f"Visited {len(df) - int((df['Status'] == 'Not visited').sum())} subdomains: "
                       f"**{len(live_df)} still running**, {dead} gone or only an error page.")

            show_dead = st.checkbox("Also show ones that are gone, error pages and not visited", value=False,
                                    key="bd_show_dead")
            st.write("Show:")
            f1, f2, f3, f4, _ = st.columns([1, 1, 1, 1, 3])
            names = {"high": "Red", "med": "Yellow", "low": "Blue", "ok": "Green"}
            wanted = [lvl for lvl, col, default in (("high", f1, True), ("med", f2, True), ("low", f3, True),
                                                    ("ok", f4, False))
                      if col.checkbox(f"{dot(lvl)} {names[lvl]}", value=default, key=f"bd_show_{lvl}")]
            shown = df if show_dead else live_df
            shown = shown[shown["Level"].isin(wanted)] if wanted else shown
            if shown.empty:
                st.info("Nothing to show with these settings. Tick more dots, or show the gone ones too.")
            else:
                # The reason (Status) sits right next to the dot, so every dot says why it's there.
                cols = ["Level", "Status", "Subdomain", "What's there", "Company", "Logged Date"]
                styled, order = dot_table(shown[cols], dot_col="Why the dot", text_col="Status")
                st.caption(":material/touch_app: **Click the box at the start of any row** to see a picture of "
                           "that website.")
                pick = st.dataframe(styled, column_order=order, width="stretch", hide_index=True,
                                    on_select="rerun", selection_mode="single-row", key="bd_table")
                picked = pick.selection.rows if pick and pick.selection else []
                if picked and picked[0] < len(shown):
                    sub = shown.iloc[picked[0]]["Subdomain"]
                    with st.container(border=True):
                        st.markdown(f"**Picture of {sub}**")
                        with st.spinner("Taking a picture. This can take up to 30 seconds..."):
                            img = checks.fetch_screenshot(f"https://{sub}")
                        if img:
                            st.image(img, width="stretch")
                        else:
                            st.caption(":material/image_not_supported: No picture available. The site may block "
                                       "screenshots or only work inside the company.")
                            if st.button("Try again", key=f"bd_retry_{sub}", icon=":material/refresh:"):
                                picture_dialog(sub, f"https://{sub}")
            legend(("high", "med", "low", "ok"))
            # Pictures of the live risky ones only (dead ones would just be blank).
            risky = live_df[live_df["Level"].isin(["high", "med"])].head(12)
            if not risky.empty:
                show_previews([(r["Subdomain"], f"https://{r['Subdomain']}", r["What's there"], r["Level"],
                                r["Status"])
                               for _, r in risky.iterrows()],
                              warm=st.session_state.pop("backdoor_warm", False),
                              intro="What the risky subdomains that are still running look like.")
            # A ready-to-send note for each company with something worth telling them about.
            to_report = live_df[live_df["Status"].isin(["Could be taken over", "Live test site"])]
            if not to_report.empty:
                st.markdown("#### :material/mail: Tell the company")
                st.markdown("Found something that matters? Here's a polite note you can send to the company's "
                            "security team. **EZIntel doesn't send it.** You copy it and send it yourself. "
                            "**Ask a grown-up to check it with you before you send it.**")
                for company, items in to_report.groupby("Company", sort=False):
                    with st.expander(f"Note for {company} ({len(items)} thing(s) to report)",
                                     icon=":material/edit_note:",
                                     expanded=bool((items["Status"] == "Could be taken over").any())):
                        contacts = security_contacts_cached(company)
                        if contacts:
                            st.markdown("**Send it to:** " + ", ".join(f"`{c.removeprefix('mailto:')}`" for c in contacts)
                                        + " (from the company's official security.txt file).")
                        else:
                            st.markdown(f"**Where to send it:** look on {company} for a page called "
                                        "\"Security\", \"Report a vulnerability\" or \"Responsible disclosure\". "
                                        "If there isn't one, use their Contact Us page. If nobody answers, you can "
                                        "report it to the [Australian Cyber Security Centre]"
                                        "(https://www.cyber.gov.au/report-and-recover/report).")
                        note = checks.disclosure_note(company, items.to_dict("records"))
                        st.code(note, language="text", wrap_lines=True)
                        st.caption("Use the copy button in the top-right corner of the box. Put your name at the "
                                   "bottom. Don't go back and poke at these pages: just tell them and let them fix it.")

            csv = df.to_csv(index=False).encode("utf-8")
            st.download_button("Download report (CSV)", csv, "ezintel_backdoor_report.csv", "text/csv",
                               icon=":material/download:", on_click="ignore")

        show_guide(guides.BACKDOOR, expanded=bool(high_count or med_count))

    # --- TAB 2: SUPPLIER WATCHDOG ---
    with tab2:
        supplier_issue = False
        st.header("Supplier Watchdog")
        st.caption("Grades a website A to F on its certificate, HTTPS configuration, security headers and email anti-spoofing records.")
        partner_domain = st.text_input("Website to assess",
                                       COMPANY_WATCHLIST[0] if custom_target.strip() else "bondscouriers.com.au")
        include_subs = st.checkbox("Also check public certificate logs for risky subdomains", value=False)

        if st.button("Run security grade", type="primary", icon=":material/verified_user:") or auto_run("Supplier Watchdog"):
            clean = checks.clean_domain(partner_domain)
            with st.spinner(f"Checking {clean}..."):
                result = checks.scan_website(clean, include_subdomains=include_subs)
            grade = result.grade
            supplier_issue = grade != "A"
            record_scan("Supplier Watchdog", clean, [f.to_dict() for f in result.findings], grade)

            colour = {"A": st.success, "B": st.success, "C": st.warning}.get(grade, st.error)
            colour(f"### Security grade for `{clean}`: **{grade}**")
            c = result.counts
            m1, m2, m3, m4 = st.columns(4)
            m1.metric(dot("high"), c["high"])
            m2.metric(dot("med"), c["med"])
            m3.metric(dot("low"), c["low"])
            m4.metric("Response", f"{result.extra.get('response_ms', '-')} ms")

            if c["high"]:
                top = next(f for f in result.findings if f.level == "high")
                raise_priority(f"Partner `{clean}` scored Grade {grade}: {top.title} (Supplier Watchdog).",
                               f"{top.what_happened}\nFix: {top.easy_fix}")
            show_findings(result.findings)
            if result.extra.get("ip"):
                worst = next((f.level for f in result.findings if f.level != "ok"), "ok")
                show_previews([(clean, f"https://{clean}", f"Grade {grade}", worst)])
            legend()

            if grade == "A":
                st.markdown("---")
                st.subheader("Shareable result")
                st.code(f"EZIntel passive security check: Grade A ({pd.Timestamp.now():%b %Y})", language="text")
                st.caption("Reflects automated passive checks on the date shown. It is not a security certification.")

            report = pd.DataFrame([f.to_dict() for f in result.findings])
            st.download_button("Download report (CSV)", report.to_csv(index=False).encode("utf-8"), file_name=f"ezintel_{clean}_report.csv", mime="text/csv",
                               icon=":material/download:", on_click="ignore")

        show_guide(guides.SUPPLIER, expanded=supplier_issue)

    # --- TAB 3: LOST KEY ALARM ---
    with tab3:
        lost_key_issue = False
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
                    lost_key_issue = bool(breaches)
                    if breaches:
                        raise_priority(f"`{masked}` appeared in {len(breaches)} public data breach(es) (Lost Key Alarm).")
                        plain_english_alert(
                            "high", f"Email Found in {len(breaches)} Public Breach(es)",
                            f"This address appeared in leaks from: {', '.join(breaches)}.",
                            "Reset this account's password right away and turn on Multi-Factor Authentication (MFA).")
                    else:
                        plain_english_alert("ok", "Zero Public Breaches Found",
                                            "This email did not appear in public breach lists.")

        show_guide(guides.LOST_KEY, expanded=lost_key_issue)

    # --- TAB 4: SCAM-SMASHER ---
    with tab4:
        scam_issue = False
        st.header("Scam-Smasher")
        st.caption("Detects lookalike domains impersonating your brand, reviews each live one, and drafts takedown requests.")
        st.write("**Watchlist:**", ", ".join(COMPANY_WATCHLIST))
        look_limit = st.select_slider("How many lookalike spellings to check per company", [20, 40, 60, 100, 150],
                                      value=60, help="The sneakiest spellings are checked first. More takes longer.")
        if st.button("Find lookalike domains", type="primary", icon=":material/search:") or auto_run("Scam-Smasher"):
            level_rank = {"high": 0, "med": 1, "low": 2, "ok": 3}
            flagged = []  # (level, domain, url, verdict) across all brands, for the priority banner
            for brand in COMPANY_WATCHLIST:
                with st.spinner(f"Checking lookalikes of {brand}..."):
                    rows = checks.hunt_lookalikes(brand, look_limit)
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

                # Screenshots for every lookalike that answered with a web page.
                show_previews([(x["domain"], x["final_url"], x["verdict"], x["level"])
                               for x in reports if x["status"] is not None])

                if reports:
                    table = pd.DataFrame([{
                        "Level": x["level"],
                        "Link": x["final_url"] or f"https://{x['domain']}",
                        "Lookalike": x["domain"],
                        "Verdict": x["verdict"],
                        "Page title": x["title"],
                        "Words": x["words"],
                        "Login form": "Yes" if x["has_login_form"] else "",
                        "IP": x["ip"],
                    } for x in reports])
                    styled, order = dot_table(table)
                    st.dataframe(styled, column_order=order, width="stretch", hide_index=True,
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
                        st.markdown(f"{dot(x['level'])} {x['verdict']}: {link}. {details}")
                if reports:
                    legend()
                with st.expander(f"All lookalikes checked for {brand}"):
                    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

            scam_issue = bool(flagged)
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

        show_guide(guides.SCAM_SMASHER, expanded=scam_issue)

    # --- TAB 5: OUTAGE RADAR (same idea as Game Status, for companies) ---
    with tab5:
        outage_issue = False
        st.header("Outage Radar")
        st.caption("Is a company's website up, slow or down right now? Checks the watchlist plus any you add.")
        extra = st.text_area("Add more company websites (one per line, optional)",
                             placeholder="e.g.\ncommbank.com.au\ntelstra.com.au", height=90)
        extra_domains = [checks.clean_domain(x) for x in extra.splitlines() if checks.clean_domain(x)]
        companies = list(dict.fromkeys(COMPANY_WATCHLIST + extra_domains))[:20]
        st.write("**Checking:**", ", ".join(companies))
        if st.button("Check companies", type="primary", icon=":material/wifi:") or auto_run("Outage Radar"):
            urls = [f"https://{d}" for d in companies]
            with st.spinner(f"Checking {len(companies)} website(s)..."):
                results = checks.ping_many(urls)
            # Spike check against each company's earlier response times (before saving this one).
            before = outage_history.collect(load_overnight_history(), all_status_checks())
            levels, spikes = {}, {}
            for d, (ok, ms) in zip(companies, results):
                levels[d] = "high" if not ok else "med" if ms > 3000 else "ok"
                spikes[d] = outage_history.detect_spike(ms, [h["ms"] for h in before if h["company"] == d][-20:])
                record_scan("Outage Radar", d, [{"level": levels[d], "title": "Website status", "ms": ms}])
            spiked = [d for d in companies if spikes[d][0]]
            if spiked and not [d for d in companies if levels[d] == "high"]:
                raise_priority(f"{dot('med')} Sudden slowdown on " + ", ".join(spiked) + " (Outage Radar).")
            down = [d for d in companies if levels[d] == "high"]
            if down:
                raise_priority(f"{dot('high')} {len(down)} company website(s) look down (Outage Radar): "
                               + ", ".join(f"[{d}](https://{d})" for d in down))
            # Kept so the results (and Zoom in) survive the page refreshing.
            st.session_state.outage = {"companies": companies, "results": results, "levels": levels,
                                       "spikes": spikes}

        outage = st.session_state.get("outage")
        if outage:
            st.subheader(":material/traffic: Live status lights")
            levels, chart = outage["levels"], []
            spikes = outage.get("spikes", {})
            for d, (ok, ms) in zip(outage["companies"], outage["results"]):
                if levels[d] == "high":
                    st.error(f"{dot('high')} **{d}:** down, not responding or showing a server error",
                             icon=":material/error:")
                elif levels[d] == "med":
                    st.warning(f"{dot('med')} **{d}:** online but slow, took {ms} ms", icon=":material/warning:")
                else:
                    st.success(f"{dot('ok')} **{d}:** online, responded in {ms} ms", icon=":material/check_circle:")
                if ms:
                    chart.append({"Company": d, "Response time (ms)": ms})
            legend(("high", "med", "ok"))
            if chart:
                st.bar_chart(pd.DataFrame(chart).set_index("Company"), horizontal=True, color="#4509AE")
            outage_issue = any(v != "ok" for v in levels.values()) or any(v[0] for v in spikes.values())
            show_previews([(d, f"https://{d}", "See the site right now", levels[d]) for d in outage["companies"]],
                          intro="Each company's website right now. Click **Zoom in** under a picture to look closer.",
                          zoom=True)

        # Live spikes from the check above, then the spike watcher and the crash calendar.
        if outage:
            for d, (ok, ms) in zip(outage["companies"], outage["results"]):
                spike, normal = outage.get("spikes", {}).get(d, (False, None))
                if spike:
                    st.warning(f"{dot('med')} **{d}** just took **{ms} ms**, about {round(ms / normal)}x its "
                               f"normal {normal} ms. That's a sudden lag spike.", icon=":material/bolt:")
        monitor_section({d: f"https://{d}" for d in companies}, "Outage Radar", "store")

        show_guide(guides.OUTAGE, expanded=outage_issue)

# ==============================================================================
# MODE 2: NORMAL / GAMER MODE
# ==============================================================================
else:
    st.html('<div id="ez-tabs-anchor"></div>')
    g_tab1, g_tab2, g_tab3, g_tab4, g_tab5 = st.tabs(GAME_TABS, key="game_tabs", on_change="rerun")

    # --- GAMER TAB 1: FRIEND LINK CHECKER ---
    with g_tab1:
        st.header("Sketchy Checker")
        st.caption("Got a weird link, text, QR code or online shop? Check it here before you tap anything. "
                   "Nothing you paste or upload is saved.")
        what = st.segmented_control("What do you want to check?",
                                    [":material/link: A link", ":material/sms: A text or email",
                                     ":material/qr_code_scanner: A QR code", ":material/storefront: An online shop"],
                                    default=":material/link: A link", key="sketchy_kind") \
            or ":material/link: A link"

        if what == ":material/link: A link":
            sketchy = st.text_input("Website or link", placeholder="e.g., free-robux-claim.com")
            if st.button("Check link", type="primary", icon=":material/search:"):
                if not checks.clean_domain(sketchy):
                    st.warning("Paste a website name first!")
                else:
                    with st.spinner("Checking..."):
                        result = checks.check_sketchy_link(sketchy)
                    record_scan("Sketchy Link", result.target, [f.to_dict() for f in result.findings])
                    if result.counts["high"]:
                        raise_priority(f"`{result.target}` looks like a brand-new scam site (Sketchy Checker).")
                    show_findings(result.findings)
                    legend(("high", "med", "ok"))
                    if result.extra.get("ip"):
                        worst = next((f.level for f in result.findings if f.level != "ok"), "ok")
                        show_previews([(result.target, f"https://{result.target}", "Peek safely without opening it",
                                        worst)],
                                      intro="What this site looks like, so you don't have to open it yourself. The "
                                            "picture is taken by a screenshot service.")

        elif what == ":material/sms: A text or email":
            msg = st.text_area("Paste the message here", height=140,
                               placeholder="e.g. AusPost: your parcel is on hold, pay $2.95 at auspost-help.top")
            st.caption(":material/lock: The message is checked on our server and then forgotten. It's never saved. "
                       "Tip: cross out your name or address before pasting if you like.")
            if st.button("Check message", type="primary", icon=":material/search:"):
                if not msg.strip():
                    st.warning("Paste a message first!")
                else:
                    res = sketchy_mod.check_text(msg)
                    plain_english_alert(res.level, res.verdict,
                                        f"We found {len(res.reasons)} thing(s) worth knowing." if res.reasons
                                        else "Nothing in it looks like the usual scam tricks.",
                                        "Don't tap the link. Read \"What do I do now?\" below."
                                        if res.level in ("high", "med") else "Still, never share passwords or codes.")
                    for lvl, why in res.reasons:
                        st.markdown(f"{dot(lvl)} {why}")
                    if res.links:
                        st.markdown("**Links in the message:** " + ", ".join(f"`{x}`" for x in res.links[:5]))
                        st.caption("Want to check a link more closely? Switch to **A link** above and paste it there.")
                    legend(("high", "med", "low", "ok"))

        elif what == ":material/qr_code_scanner: A QR code":
            st.markdown("Take a photo of the QR code (or upload a screenshot). EZIntel reads it and shows **where it "
                        "really goes**, without opening it.")
            pic = st.file_uploader("Photo of the QR code", type=["png", "jpg", "jpeg", "webp"])
            st.caption(":material/lock: The picture is read and then forgotten. It's never saved.")
            if pic is not None:
                try:
                    codes = sketchy_mod.read_qr(pic.getvalue())
                except Exception:
                    codes = None
                if codes is None:
                    st.error("We couldn't open that picture. Try a PNG or JPG.")
                elif not codes:
                    st.warning("We couldn't find a QR code in that picture. Try a closer, sharper photo.",
                               icon=":material/qr_code_2:")
                for code in codes or []:
                    kind = sketchy_mod.qr_kind(code)
                    st.markdown(f"**This QR code says:** `{code[:300]}`")
                    if kind == "link":
                        target = checks.clean_domain(code if "://" in code else "https://" + code)
                        st.markdown(f"It's a link to **{target}**. Checking it now...")
                        with st.spinner("Checking the website..."):
                            result = checks.check_sketchy_link(target)
                        show_findings(result.findings)
                        legend(("high", "med", "ok"))
                    elif kind == "wifi":
                        st.info("It's a Wi-Fi login. Only join Wi-Fi from places you trust.", icon=":material/wifi:")
                    elif kind == "crypto":
                        plain_english_alert("high", "It asks you to send crypto",
                                            "This QR code is a crypto payment address.",
                                            "Never send crypto because a QR code, message or stranger asked.")
                    elif kind == "message":
                        st.info("It opens a new email, text or phone call. Check who it goes to before you send "
                                "anything.", icon=":material/sms:")
                    else:
                        st.info("It's just some text, not a link.", icon=":material/notes:")

        else:
            shop = st.text_input("Online shop's website", placeholder="e.g., cheap-sneakers-sale.shop")
            if st.button("Check shop", type="primary", icon=":material/search:"):
                if not checks.clean_domain(shop):
                    st.warning("Type the shop's website first!")
                else:
                    with st.spinner("Looking at the shop (one normal visit, like a shopper)..."):
                        res = sketchy_mod.check_shop(shop)
                    plain_english_alert(res["level"], f"{res['verdict']}: {res['domain']}",
                                        (f"Page title: {res['title']}. " if res["title"] else "")
                                        + f"We checked {len(res['reasons'])} thing(s).",
                                        "Read \"What do I do now?\" below before you buy anything.")
                    for lvl, why in res["reasons"]:
                        st.markdown(f"{dot(lvl)} {why}")
                    legend(("high", "med", "low", "ok"))
                    if res["level"] != "high" or res["title"]:
                        show_previews([(res["domain"], f"https://{res['domain']}", "The shop right now",
                                        res["level"])],
                                      intro="What the shop looks like, without you opening it.")

        show_guide(guides.SKETCHY)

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
        show_guide(guides.EMAIL_LEAK)

    # --- GAMER TAB 3: LIVE GAME STATUS LIGHTS ---
    with g_tab3:
        st.header("Game Status")
        st.caption("Is it the game or your connection? Search for a game, or check the popular ones.")

        def run_game_check(picked: list[tuple[str, str]]):
            with st.spinner(f"Checking {len(picked)} game(s)..."):
                results = checks.ping_many([u for _, u in picked])
            st.session_state.gamestatus = [(n, u, ok, ms) for (n, u), (ok, ms) in zip(picked, results)]
            for (n, u), (ok, ms) in zip(picked, results):  # adds to the game crash history
                level = "high" if not ok else "med" if ms > 3000 else "ok"
                record_scan("Game Status", n, [{"level": level, "title": "Website status", "ms": ms}])

        with st.form("game_search", border=False):
            q_col, b_col = st.columns([4, 1], vertical_alignment="bottom")
            query = q_col.text_input("Search for a game", placeholder="e.g. Minecraft, Valorant, CoD, or a website")
            searched = b_col.form_submit_button("Check game", type="primary", icon=":material/search:",
                                                width="stretch")
        if searched:
            match, suggestions = games_db.find_game(query)
            if match:
                run_game_check([match])
            elif suggestions:
                st.warning("Couldn't find that exact game. Did you mean: " + ", ".join(f"**{x}**" for x in suggestions) + "?",
                           icon=":material/help:")
            elif query.strip():
                st.warning("We don't know that game yet. Try typing its website instead, like `minecraft.net`.",
                           icon=":material/help:")
        if st.button("Check popular games (" + ", ".join(games_db.POPULAR) + ")", icon=":material/wifi:") \
                or auto_run("Game Status"):
            run_game_check([(n, games_db.GAMES[n]) for n in games_db.POPULAR])
        with st.expander("Games we know by name"):
            st.write(", ".join(sorted(games_db.GAMES)))

        # Kept so results (and Zoom in) stay on screen.
        results = st.session_state.get("gamestatus") or []
        game_level = {}
        for game, url, ok, ms in results:
            game_level[game] = "ok" if ok else "high"
            if ok:
                st.success(f"{dot('ok')} **{game}:** online, responded in {ms} ms", icon=":material/check_circle:")
            else:
                st.error(f"{dot('high')} **{game}:** not responding or very slow", icon=":material/error:")
        if results:
            legend(("high", "ok"))
            show_previews([(g, u, "See the site right now", game_level[g]) for g, u, _, _ in results],
                          intro="Each game's website right now. Handy for spotting a \"down for maintenance\" "
                                "notice. Click **Zoom in** to look closer.", zoom=True)

        # Spike watcher and crash calendar for the games just checked (or the popular ones).
        game_targets = ({g: u for g, u, _, _ in results} if results
                        else {n: games_db.GAMES[n] for n in games_db.POPULAR})
        monitor_section(game_targets, "Game Status", "game")
        show_guide(guides.GAME_STATUS)

    # --- GAMER TAB 4: HOW FAST COULD AN AI GUESS IT? ---
    with g_tab4:
        st.header("How Fast Could an AI Guess It?")
        st.caption("Type a password or a username and see how long a super-fast guessing computer would take to "
                   "crack it. The test runs only on your device: nothing you type leaves your screen.")
        st.iframe(guess_test.HTML, height=560)
        st.caption("Tip: if you'd rather not type your real password, type one that's built the same way "
                   "(same length, same kinds of letters and numbers). Strength estimates by zxcvbn, Dropbox's "
                   "open-source password checker.")
        show_guide(guides.GUESS_TEST)

    # --- GAMER TAB 5: SPOT THE SCAM (practice game) ---
    with g_tab5:
        st.header("Spot the Scam")
        st.caption("Can you tell a scam from a real message? Practise with made-up examples. Nothing is saved.")
        if "quiz_order" not in st.session_state:
            import random
            st.session_state.quiz_order = random.sample(range(len(quiz.QUESTIONS)), len(quiz.QUESTIONS))
            st.session_state.quiz_i, st.session_state.quiz_score, st.session_state.quiz_answer = 0, 0, None
        order, qi = st.session_state.quiz_order, st.session_state.quiz_i
        total = len(order)

        def _quiz_pick(said_scam: bool):
            src, text, is_scam, why = quiz.QUESTIONS[st.session_state.quiz_order[st.session_state.quiz_i]]
            right = said_scam == is_scam
            st.session_state.quiz_score += int(right)
            st.session_state.quiz_answer = (right, is_scam, why)

        def _quiz_next():
            st.session_state.quiz_i += 1
            st.session_state.quiz_answer = None

        def _quiz_restart():
            for k in ("quiz_order", "quiz_i", "quiz_score", "quiz_answer"):
                st.session_state.pop(k, None)

        if qi < total:
            src, text, is_scam, why = quiz.QUESTIONS[order[qi]]
            st.progress(qi / total, text=f"Question {qi + 1} of {total} · Score: {st.session_state.quiz_score}")
            with st.container(border=True):
                st.caption(f":material/mail: {src}")
                st.markdown(f"### {text}")
            ans = st.session_state.quiz_answer
            if ans is None:
                c1, c2 = st.columns(2)
                c1.button("It's a scam", icon=":material/gpp_bad:", width="stretch", type="primary",
                          on_click=_quiz_pick, args=(True,), key=f"quiz_scam_{qi}")
                c2.button("It's real", icon=":material/verified:", width="stretch",
                          on_click=_quiz_pick, args=(False,), key=f"quiz_real_{qi}")
            else:
                right, was_scam, why = ans
                (st.success if right else st.error)(
                    ("**Correct!** " if right else "**Not quite.** ")
                    + ("It's a scam. " if was_scam else "It's real. ") + why)
                st.button("Next question" if qi + 1 < total else "See my score", type="primary",
                          icon=":material/arrow_forward:", on_click=_quiz_next, key=f"quiz_next_{qi}")
        else:
            score = st.session_state.quiz_score
            name, msg = quiz.badge(score, total)
            if score == total:
                st.balloons()
            with st.container(border=True):
                st.markdown(f"## :material/military_tech: {name}")
                st.markdown(f"You got **{score} out of {total}**. {msg}")
            st.button("Play again", icon=":material/replay:", on_click=_quiz_restart, type="primary")
        show_guide(guides.QUIZ)

footer()

# After a jump from the daily report, scroll down to the tab with the results. The jump number
# makes this a new script every time, so the second, third... jumps scroll too.
if st.session_state.pop("jump_now", False):
    st.html(f"""<script>/* jump {st.session_state.get("jump_count", 0)} */
      setTimeout(() => {{
        const a = document.getElementById("ez-tabs-anchor");
        if (a) a.scrollIntoView({{behavior: "smooth", block: "start"}});
      }}, 700);
    </script>""", unsafe_allow_javascript=True)

# Remember this visitor's results and sign-ins, so a page refresh doesn't wipe them.
remember.save()

# Save this run's website/game status checks to the permanent history on GitHub.
if permanent.flush():
    load_saved_checks.clear()
