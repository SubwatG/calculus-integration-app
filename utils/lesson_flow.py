"""utils/lesson_flow.py

Shared lesson navigation, vibrant Bauhaus section accents, visual focal
styling (metrics, formulas, tables), and semantic callout cards for the
six interactive calculus lesson pages.
"""

import streamlit as st


CALLOUT_STYLES: dict[str, dict[str, str]] = {
    "concept": {
        "default_badge": "หัวใจสำคัญ",
        "bg": "#DBEAFE",
        "bg_end": "#EFF6FF",
        "accent": "#2563EB",
        "badge_bg": "#93C5FD",
        "badge_ink": "#1E3A8A",
    },
    "caution": {
        "default_badge": "ข้อควรระวัง",
        "bg": "#FFEDD5",
        "bg_end": "#FFFBEB",
        "accent": "#EA580C",
        "badge_bg": "#FDBA74",
        "badge_ink": "#7C2D12",
    },
    "tip": {
        "default_badge": "แนวทางสังเกต",
        "bg": "#D1FAE5",
        "bg_end": "#ECFDF5",
        "accent": "#059669",
        "badge_bg": "#6EE7B7",
        "badge_ink": "#064E3B",
    },
    "alert": {
        "default_badge": "กรณีพิเศษ",
        "bg": "#FFE4E6",
        "bg_end": "#FFF1F2",
        "accent": "#E11D48",
        "badge_bg": "#FDA4AF",
        "badge_ink": "#881337",
    },
}

_SECTION_ACCENT_CSS = """
<style>
/* Vibrant 3-part lesson jump pills & color-coded section headers */
.lesson-jump[href="#concept"], #concept {--accent-paper:#FDA4AF;--accent-soft:#FFE4E6;--accent-bar:#FB7185}
.lesson-jump[href="#practice"], #practice {--accent-paper:#FDE047;--accent-soft:#FEF9C3;--accent-bar:#EAB308}
.lesson-jump[href="#calculate"], #calculate {--accent-paper:#7DD3FC;--accent-soft:#E0F2FE;--accent-bar:#0284C7}

nav a.lesson-jump {
  background: linear-gradient(135deg, var(--accent-paper) 0%, var(--accent-soft) 100%);
  box-shadow: 3px 3px 0px #18181B;
  transition: transform 0.12s ease-out, box-shadow 0.12s ease-out, background 0.12s ease-out;
}
nav a.lesson-jump:is(:hover,:focus-visible) {
  background: #FFFFFF;
  outline: 2.5px solid #18181B;
  transform: translate(-1.5px, -1.5px);
  box-shadow: 4.5px 4.5px 0px #18181B;
}

:is(#concept,#practice,#calculate) {
  background: linear-gradient(90deg, var(--accent-bar) 0 14px, var(--accent-soft) 14px 48%, #FFFFFF 100%);
  border: 2.5px solid #18181B;
  border-radius: 14px;
  box-shadow: 4px 4px 0px #18181B;
  padding: 12px 14px 12px 26px !important;
  margin: 14px 4px 10px 0 !important;
  width: calc(100% - 4px);
  box-sizing: border-box;
}

/* Make key computed results (metrics) POP like Bauhaus trophy cards */
div[data-testid="stMetric"] {
  background: linear-gradient(135deg, #FEF9C3 0%, #FFFFFF 75%) !important;
  border: 2.5px solid #18181B !important;
  border-left: 8px solid #F59E0B !important;
  border-radius: 14px !important;
  box-shadow: 4px 4px 0px #18181B !important;
  padding: 14px 18px !important;
}
div[data-testid="stMetricLabel"] p {
  font-weight: 700 !important;
  color: #78350F !important;
}
div[data-testid="stMetricValue"] {
  color: #1D4ED8 !important;
  font-weight: 800 !important;
}

/* Solid opaque white cards for bordered concept and table containers (Streamlit 1.67+) */
[data-testid="stVerticalBlock"] [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] table),
[data-testid="stVerticalBlock"] [data-testid="stVerticalBlock"]:has(> [data-testid="stHorizontalBlock"]):has(> [data-testid="stElementContainer"] .katex-display) {
  background-color: #FFFFFF !important;
  border: 2.5px solid #18181B !important;
  border-radius: 14px !important;
  box-shadow: 4px 4px 0px #18181B !important;
  padding: 1.15rem !important;
}

/* Vibrant Bauhaus tables inside lesson pages */
div[data-testid="stMarkdownContainer"] table {
  border: 2.5px solid #18181B !important;
  box-shadow: 4px 4px 0px #18181B !important;
}
div[data-testid="stMarkdownContainer"] table th {
  background: linear-gradient(180deg, #FDE047 0%, #FEF08A 100%) !important;
  color: #18181B !important;
}
div[data-testid="stMarkdownContainer"] table tbody tr:nth-child(even) {
  background-color: #FFFDF2 !important;
}
div[data-testid="stMarkdownContainer"] table tbody tr:hover {
  background-color: #FEF08A !important;
}

/* Crisp Bauhaus pop on interactive preset and action buttons */
div[data-testid="stButton"] button {
  border: 2px solid #18181B !important;
  border-radius: 10px !important;
  box-shadow: 2.5px 2.5px 0px #18181B !important;
  transition: transform 0.1s ease-out, box-shadow 0.1s ease-out, background-color 0.12s ease-out !important;
}
div[data-testid="stButton"] button:hover:not(:disabled) {
  background-color: #FDE047 !important;
  color: #18181B !important;
  transform: translate(-1px, -1px) !important;
  box-shadow: 3.5px 3.5px 0px #18181B !important;
}
</style>
"""

_CALLOUT_CSS = """
<style>
[data-testid="stVerticalBlockBorderWrapper"]:has(.calc-callout-concept),
[data-testid="stVerticalBlock"] [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .calc-callout-concept) {
  background: linear-gradient(135deg, #DBEAFE 0%, #EFF6FF 100%) !important;
  border: 2.5px solid #18181B !important;
  border-left: 9px solid #2563EB !important;
  border-radius: 14px !important;
  box-shadow: 4px 4px 0px #18181B !important;
  padding: 1rem 1.15rem !important;
}
[data-testid="stVerticalBlockBorderWrapper"]:has(.calc-callout-caution),
[data-testid="stVerticalBlock"] [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .calc-callout-caution) {
  background: linear-gradient(135deg, #FFEDD5 0%, #FFFBEB 100%) !important;
  border: 2.5px solid #18181B !important;
  border-left: 9px solid #EA580C !important;
  border-radius: 14px !important;
  box-shadow: 4px 4px 0px #18181B !important;
  padding: 1rem 1.15rem !important;
}
[data-testid="stVerticalBlockBorderWrapper"]:has(.calc-callout-tip),
[data-testid="stVerticalBlock"] [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .calc-callout-tip) {
  background: linear-gradient(135deg, #D1FAE5 0%, #ECFDF5 100%) !important;
  border: 2.5px solid #18181B !important;
  border-left: 9px solid #059669 !important;
  border-radius: 14px !important;
  box-shadow: 4px 4px 0px #18181B !important;
  padding: 1rem 1.15rem !important;
}
[data-testid="stVerticalBlockBorderWrapper"]:has(.calc-callout-alert),
[data-testid="stVerticalBlock"] [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .calc-callout-alert) {
  background: linear-gradient(135deg, #FFE4E6 0%, #FFF1F2 100%) !important;
  border: 2.5px solid #18181B !important;
  border-left: 9px solid #E11D48 !important;
  border-radius: 14px !important;
  box-shadow: 4px 4px 0px #18181B !important;
  padding: 1rem 1.15rem !important;
}
</style>
"""


def get_callout_style(kind: str) -> dict[str, str]:
    """Return semantic color tokens for a callout kind (defaults to concept)."""
    return CALLOUT_STYLES.get(kind, CALLOUT_STYLES["concept"])


def render_callout(
    kind: str,
    title: str,
    body: str,
    *,
    badge: str | None = None,
) -> None:
    """Render a vibrant color-coded Bauhaus highlight box with full KaTeX support."""
    normalized_kind = kind if kind in CALLOUT_STYLES else "concept"
    style = get_callout_style(normalized_kind)
    badge_label = badge or style["default_badge"]

    st.markdown(_CALLOUT_CSS, unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown(
            f"""
            <div class="calc-callout-{normalized_kind}" style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:8px;padding-bottom:7px;border-bottom:2px dashed {style['accent']}55;">
                <span style="background-color:{style['badge_bg']};color:{style['badge_ink']};border:1.5px solid #18181B;border-radius:8px;padding:3px 11px;font-size:13px;font-weight:800;box-shadow:2px 2px 0px #18181B;">{badge_label}</span>
                <span style="font-size:15.5px;font-weight:800;color:#18181B;">{title}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(body)


def render_lesson_nav() -> None:
    """Render the 3-part lesson jump bar and color-coded section headers."""
    st.html("""
<nav aria-label="ส่วนของบทเรียน" style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:6px">
<style>
:is(#concept,#practice,#calculate) {scroll-margin-top:5rem;font-size:clamp(20px,5.3vw,30px)!important;line-height:1.4}
.lesson-jump:focus {background:#fde047}
.lesson-jump {display:flex;align-items:center;justify-content:center;flex:1;min-height:46px;
 border:2.5px solid #18181b;border-radius:12px;background:#fff;color:#18181b!important;
 font-weight:800;text-decoration:none!important;white-space:nowrap;font-size:clamp(14.5px,2vw,17.5px)}
.lesson-jump:hover,.lesson-jump:focus-visible {background:#fde047;box-shadow:3px 3px #18181b}
</style>
<a class="lesson-jump" href="#concept">01 แนวคิด</a>
<a class="lesson-jump" href="#practice">02 ทดลอง</a>
<a class="lesson-jump" href="#calculate">03 คำนวณ</a>
</nav>
""")
    if st.query_params.get("plain") == "1":
        st.html('<style>[data-testid="stMain"] {background: #FFF0F5 !important}</style>')
    else:
        st.html(_SECTION_ACCENT_CSS)
