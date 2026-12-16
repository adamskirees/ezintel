"""Look and feel: page styling, branded header and footer."""

import base64
import os

import streamlit as st

VERSION = "1.2"

# Coloured dots (a plain text circle coloured with CSS/Markdown, not an emoji).
DOT = "\u25CF"
LEVELS = {
    "high": ("red", "#D93025", "Fix this first"),
    "med": ("yellow", "#D4A000", "Worth checking soon"),
    "low": ("blue", "#1F6FD1", "Small improvement, or just so you know"),
    "ok": ("green", "#1E8E3E", "All good"),
}


def dot(level: str) -> str:
    """Markdown for a coloured dot, for alerts, labels and captions."""
    return f":{LEVELS.get(level, LEVELS['low'])[0]}[{DOT}]"


def dot_html(level: str) -> str:
    return f'<span style="color:{LEVELS.get(level, LEVELS["low"])[1]}">{DOT}</span>'


def legend(levels=("high", "med", "low", "ok")) -> None:
    """The key that explains what each dot colour means."""
    st.caption("**Key:** " + " &nbsp;&nbsp; ".join(f"{dot(l)} {LEVELS[l][2]}" for l in levels))


def dot_table(df, level_col: str = "Level", dot_col: str = "\u00A0", text_col: str | None = None):
    """Put a coloured dot column first, coloured by level_col, and hide level_col.

    With text_col, that column's words go in the same cell as the dot ("● Live login page").
    Returns (styler, column_order) for st.dataframe.
    """
    df = df.copy()
    if text_col:
        df.insert(0, dot_col, [f"{DOT} {t}" for t in df.pop(text_col)])
    else:
        df.insert(0, dot_col, DOT)
    colours = {k: v[1] for k, v in LEVELS.items()}

    def paint(row):
        c = colours.get(row[level_col], colours["low"])
        return [f"color: {c}; font-weight: 600" if col == dot_col else "" for col in row.index]

    order = [c for c in df.columns if c != level_col]
    return df.style.apply(paint, axis=1), order

ASSETS = os.path.join(os.path.dirname(__file__), "..", "assets")


def asset(name: str) -> str:
    """Path to an image in assets/ (logo.png, logo_business.png, icon_personal.png, ...)."""
    return os.path.join(ASSETS, name)


def mode_icon(mode: str) -> str:
    """Logo icon for a mode: headphones for personal (gamer) mode, tie for business, both for the welcome screen."""
    return asset({"business": "icon_business.png", "personal": "icon_personal.png"}.get(mode, "icon_full.png"))


def _data_uri(path: str) -> str:
    with open(path, "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode()

CSS = """
<style>
  #MainMenu, footer, [data-testid="stToolbar"] {visibility: hidden;}
  /* ...but always keep the button that opens the sidebar (Owner tools, watchlist) */
  /* No white bar across the top of the page: the header is see-through and doesn't block clicks. */
  [data-testid="stHeader"] {background: transparent !important; height: 0 !important; min-height: 0 !important;
      pointer-events: none; box-shadow: none !important;}
  [data-testid="stDecoration"] {display: none;}
  [data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"] {visibility: visible !important;
      position: fixed !important; top: 10px; left: 10px; z-index: 999990; pointer-events: auto;
      background:#4509AE; color:#fff !important; border-radius:999px; box-shadow: 0 2px 8px rgba(20,36,59,.25);}
  [data-testid="stExpandSidebarButton"] svg, [data-testid="stSidebarCollapsedControl"] svg {fill:#fff; color:#fff;}
  .block-container {padding-top: 1.6rem; max-width: 1200px;}

  .ez-header {display:flex; align-items:center; justify-content:space-between; gap:1rem;
              padding: 0.9rem 1.2rem; border:1px solid #DCE3EC; border-radius:10px;
              background: linear-gradient(90deg, #F5F8FC 0%, #FFFFFF 100%); margin-bottom: 1rem;}
  .ez-brand {display:flex; align-items:center; gap:0.8rem;}
  .ez-logo {width:52px; height:52px; border-radius:10px; display:block;}
  .ez-name {font-size:1.55rem; font-weight:700; color:#14243B; letter-spacing:-0.01em; line-height:1.1;}
  .ez-tag {font-size:0.9rem; color:#5A6B82; margin-top:2px;}
  .ez-pills {display:flex; gap:0.4rem; flex-wrap:wrap;}
  .ez-pill {font-size:0.75rem; font-weight:600; padding:0.25rem 0.6rem; border-radius:999px;
            background:#EFE8FB; color:#4509AE; border:1px solid #D9C9F5; white-space:nowrap;}

  h2 {font-weight:650 !important; color:#14243B; letter-spacing:-0.01em;}
  [data-baseweb="tab-list"] {gap: 0.25rem; border-bottom:1px solid #DCE3EC;}
  [data-baseweb="tab"] {font-weight:600; padding: 0.4rem 0.9rem;}
  [data-testid="stMetric"] {background:#F5F8FC; border:1px solid #DCE3EC; border-radius:8px; padding:0.6rem 0.8rem;}
  [data-testid="stAlert"] {border-radius:8px;}
  [data-testid="stSidebar"] {background:#F5F8FC; border-right:1px solid #DCE3EC;}

  .st-key-gate_code input, .st-key-owner_code input {-webkit-text-security: disc; text-security: disc;}
  input:focus::placeholder, textarea:focus::placeholder {color: transparent !important; opacity: 0 !important;}
  [data-testid="InputInstructions"] {display: none !important;}  /* hide "Press Enter to apply" */
  .ez-cal {overflow-x:auto; margin:0.3rem 0 0.6rem;}
  .ez-cal-title {font-size:0.8rem; color:#5A6B82; margin-bottom:4px;}
  .ez-cal table {border-collapse:separate; border-spacing:3px; font-size:0.72rem;}
  .ez-cal th {font-weight:500; color:#5A6B82; text-align:center; padding:0;}
  .ez-cal th.ez-co {text-align:right; padding-right:8px; color:#14243B; white-space:nowrap; font-size:0.8rem;}
  .ez-cal td {padding:0;}
  .ez-day {display:block; width:16px; height:16px; border-radius:4px;}
  .ez-footer {margin-top:2.5rem; padding-top:1rem; border-top:1px solid #DCE3EC;
              font-size:0.8rem; color:#5A6B82; line-height:1.5;}
  .ez-footer b {color:#14243B;}
</style>
"""


def _flat(html: str) -> str:
    """Put HTML on one line. Indented lines after a blank line are read by
    Markdown as a code block, which made the header show up as raw text."""
    return " ".join(line.strip() for line in html.splitlines() if line.strip())


def apply_style() -> None:
    st.markdown(_flat(CSS), unsafe_allow_html=True)


def header(mode_label: str, mode: str = "welcome", badge: str = "") -> None:
    """Top banner with the logo and the 'why EZIntel stands out' talking button."""
    from ezintel import pitch
    st.iframe(pitch.banner_html(_data_uri(mode_icon(mode)),
                                [mode_label] + ([badge] if badge else []) + ["Passive checks only", "Public data sources"]),
              height="content")
    st.markdown('<div style="height:0.6rem"></div>', unsafe_allow_html=True)


def footer() -> None:
    st.markdown(_flat(
        f"""
        <div class="ez-footer">
          <b>About EZIntel.</b> EZIntel is an independent tool that reviews a website's public security posture
          using passive methods: public certificate transparency logs (crt.sh), DNS and WHOIS records,
          the XposedOrNot breach database, a single standard page visit, and website pictures from WordPress mShots and thum.io. It does not probe, test
          or attempt to access any system.<br>
          <b>Disclaimer.</b> Results are automated and indicative only. They are not a penetration test,
          audit or security certification, and should be confirmed by a qualified professional before action
          is taken. Only check domains you own or are authorised to assess.<br>
          EZIntel v{VERSION}
        </div>
        """),
        unsafe_allow_html=True,
    )
