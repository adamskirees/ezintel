"""Look and feel: page styling, branded header and footer."""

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


def dot_table(df, level_col: str = "Level", dot_col: str = "\u00A0"):
    """Put a coloured dot column first, coloured by level_col, and hide level_col.

    Returns (styler, column_order) for st.dataframe.
    """
    df = df.copy()
    df.insert(0, dot_col, DOT)
    colours = {k: v[1] for k, v in LEVELS.items()}

    def paint(row):
        c = colours.get(row[level_col], colours["low"])
        return [f"color: {c}; font-size: 1.1em" if col == dot_col else "" for col in row.index]

    order = [c for c in df.columns if c != level_col]
    return df.style.apply(paint, axis=1), order

LOGO_SVG = """
<svg width="40" height="40" viewBox="0 0 40 40" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <path d="M20 3 L34 8 V19 C34 28 28 34.5 20 37 C12 34.5 6 28 6 19 V8 Z" fill="#1F4E8C"/>
  <path d="M20 7 L30.5 10.8 V19.2 C30.5 26 26.2 31 20 33.2 Z" fill="#2E6FBF"/>
  <path d="M14 20.5 L18.3 24.8 L26.5 15.8" fill="none" stroke="#FFFFFF" stroke-width="3"
        stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""

CSS = """
<style>
  #MainMenu, footer, [data-testid="stToolbar"] {visibility: hidden;}
  .block-container {padding-top: 1.6rem; max-width: 1200px;}

  .ez-header {display:flex; align-items:center; justify-content:space-between; gap:1rem;
              padding: 0.9rem 1.2rem; border:1px solid #DCE3EC; border-radius:10px;
              background: linear-gradient(90deg, #F5F8FC 0%, #FFFFFF 100%); margin-bottom: 1rem;}
  .ez-brand {display:flex; align-items:center; gap:0.8rem;}
  .ez-name {font-size:1.55rem; font-weight:700; color:#14243B; letter-spacing:-0.01em; line-height:1.1;}
  .ez-tag {font-size:0.9rem; color:#5A6B82; margin-top:2px;}
  .ez-pills {display:flex; gap:0.4rem; flex-wrap:wrap;}
  .ez-pill {font-size:0.75rem; font-weight:600; padding:0.25rem 0.6rem; border-radius:999px;
            background:#E8EFF8; color:#1F4E8C; border:1px solid #CBD9EC; white-space:nowrap;}

  h2 {font-weight:650 !important; color:#14243B; letter-spacing:-0.01em;}
  [data-baseweb="tab-list"] {gap: 0.25rem; border-bottom:1px solid #DCE3EC;}
  [data-baseweb="tab"] {font-weight:600; padding: 0.4rem 0.9rem;}
  [data-testid="stMetric"] {background:#F5F8FC; border:1px solid #DCE3EC; border-radius:8px; padding:0.6rem 0.8rem;}
  [data-testid="stAlert"] {border-radius:8px;}
  [data-testid="stSidebar"] {background:#F5F8FC; border-right:1px solid #DCE3EC;}

  .ez-peek-grid {display:flex; flex-wrap:wrap; gap:0.5rem; margin:0.4rem 0 1rem;}
  .ez-peek {position:relative; padding:0.45rem 0.75rem; border:1px solid #DCE3EC; border-radius:8px;
            background:#F5F8FC; font-size:0.85rem; cursor:default;}
  .ez-peek a {font-weight:600; color:#1F4E8C; text-decoration:none;}
  .ez-peek .ez-verdict {display:block; color:#5A6B82; font-size:0.75rem;}
  .ez-peek .ez-shot {display:none; position:absolute; z-index:9999; top:100%; left:0; margin-top:6px;
                     width:480px; background:#FFFFFF; border:1px solid #CBD9EC; border-radius:8px;
                     box-shadow:0 10px 30px rgba(20,36,59,0.25); padding:6px;}
  .ez-peek .ez-shot img {width:100%; border-radius:4px; display:block; min-height:120px; background:#F3F6FA;}
  .ez-peek .ez-shot small {display:block; color:#5A6B82; margin-top:4px; font-size:0.7rem;}
  .ez-peek:hover .ez-shot {display:block;}
  [data-testid="stMarkdownContainer"]:has(.ez-peek-grid), [data-testid="stElementContainer"]:has(.ez-peek-grid),
  [data-baseweb="tab-panel"] {overflow:visible !important;}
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


def header(mode_label: str) -> None:
    st.markdown(_flat(
        f"""
        <div class="ez-header">
          <div class="ez-brand">
            {LOGO_SVG}
            <div>
              <div class="ez-name">EZIntel</div>
              <div class="ez-tag">Passive threat intelligence for Australian organisations</div>
            </div>
          </div>
          <div class="ez-pills">
            <span class="ez-pill">{mode_label}</span>
            <span class="ez-pill">Passive checks only</span>
            <span class="ez-pill">Public data sources</span>
          </div>
        </div>
        """),
        unsafe_allow_html=True,
    )


def preview_grid(items: list[dict]) -> None:
    """Chips for each site; hovering one shows a screenshot of the page.

    items: dicts with domain, url, verdict, shot (screenshot image URL).
    """
    from html import escape

    chips = []
    for it in items:
        url = it["url"] if it["url"].startswith(("http://", "https://")) else "https://" + it["domain"]
        chips.append(
            f'<div class="ez-peek">'
            f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer nofollow">{escape(it["domain"])}</a>'
            f'<span class="ez-verdict">{dot_html(it.get("level", "low"))} {escape(it["verdict"])}</span>'
            f'<div class="ez-shot"><img src="{escape(it["shot"], quote=True)}" loading="lazy" '
            f'referrerpolicy="no-referrer" alt="Screenshot of {escape(it["domain"], quote=True)}">'
            f'<small>Screenshot by WordPress mShots. If you see a loading picture, hover again in a few seconds.</small></div>'
            f'</div>'
        )
    st.markdown('<div class="ez-peek-grid">' + "".join(chips) + "</div>", unsafe_allow_html=True)


def footer() -> None:
    st.markdown(_flat(
        f"""
        <div class="ez-footer">
          <b>About EZIntel.</b> EZIntel is an independent tool that reviews a website's public security posture
          using passive methods: public certificate transparency logs (crt.sh), DNS and WHOIS records,
          the XposedOrNot breach database, a single standard page visit, and website previews from WordPress mShots. It does not probe, test
          or attempt to access any system.<br>
          <b>Disclaimer.</b> Results are automated and indicative only. They are not a penetration test,
          audit or security certification, and should be confirmed by a qualified professional before action
          is taken. Only check domains you own or are authorised to assess.<br>
          EZIntel v{VERSION}
        </div>
        """),
        unsafe_allow_html=True,
    )
