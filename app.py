import json
import sys
import uuid
from collections import Counter
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st
from langgraph.types import Command

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from talent_scout.graph import scout_graph
from talent_scout.render import render_market_report


st.set_page_config(
    page_title="Talent Market Scout",
    layout="wide",
    initial_sidebar_state="expanded",
)

THEME = {
    "page": "#F3F1FC",
    "surface": "#FFFFFF",
    "soft": "#EFECFF",
    "text": "#172440",
    "muted": "#68738B",
    "border": "#E6E3F0",
    "accent": "#5B3FD6",
    "accent_dark": "#4A31BD",
    "sidebar": "#121A33",
    "nav_active": "#5B3FD6",
}
if "theme" not in st.session_state:
    st.session_state.theme = "Light"

if "thread_id" not in st.session_state:
    st.session_state.thread_id = None

if "pending_clarification" not in st.session_state:
    st.session_state.pending_clarification = False

if "clarification_questions" not in st.session_state:
    st.session_state.clarification_questions = []

if "market_result" not in st.session_state:
    st.session_state.market_result = None

if "active_page" not in st.session_state:
    st.session_state.active_page = "Home"


# ---------------------------------------------------------------------------
# Icons: Lucide (lucide.dev, ISC licence) path data, one consistent stroke set
# ---------------------------------------------------------------------------
LUCIDE = {
    "briefcase": (
        "<rect width='20' height='14' x='2' y='7' rx='2' ry='2'/>"
        "<path d='M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16'/>"
    ),
    "map-pin": (
        "<path d='M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z'/>"
        "<circle cx='12' cy='10' r='3'/>"
    ),
    "users": (
        "<path d='M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2'/>"
        "<circle cx='9' cy='7' r='4'/>"
        "<path d='M22 21v-2a4 4 0 0 0-3-3.87'/>"
        "<path d='M16 3.13a4 4 0 0 1 0 7.75'/>"
    ),
    "laptop": (
        "<path d='M20 16V7a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v9m16 0H4m16 0 "
        "1.28 2.55a1 1 0 0 1-.9 1.45H3.62a1 1 0 0 1-.9-1.45L4 16'/>"
    ),
    "globe": (
        "<circle cx='12' cy='12' r='10'/>"
        "<path d='M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20'/>"
        "<path d='M2 12h20'/>"
    ),
    "banknote": (
        "<rect width='20' height='12' x='2' y='6' rx='2'/>"
        "<circle cx='12' cy='12' r='2'/><path d='M6 12h.01M18 12h.01'/>"
    ),
    "percent": (
        "<line x1='19' x2='5' y1='5' y2='19'/>"
        "<circle cx='6.5' cy='6.5' r='2.5'/>"
        "<circle cx='17.5' cy='17.5' r='2.5'/>"
    ),
    "star": (
        "<polygon points='12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 "
        "12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2'/>"
    ),
    "shield-check": (
        "<path d='M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 "
        "4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 "
        "1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z'/>"
        "<path d='m9 12 2 2 4-4'/>"
    ),
    "search": "<circle cx='11' cy='11' r='8'/><path d='m21 21-4.3-4.3'/>",
    "bar-chart": (
        "<line x1='12' x2='12' y1='20' y2='10'/>"
        "<line x1='18' x2='18' y1='20' y2='4'/>"
        "<line x1='6' x2='6' y1='20' y2='16'/>"
    ),
    "info": (
        "<circle cx='12' cy='12' r='10'/><path d='M12 16v-4'/>"
        "<path d='M12 8h.01'/>"
    ),
}


def icon_svg(name, size=20, stroke_width=2):
    """Inline SVG that inherits its colour from the surrounding text."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" '
        f'height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="currentColor" stroke-width="{stroke_width}" '
        'stroke-linecap="round" stroke-linejoin="round">'
        + LUCIDE[name].replace("'", '"')
        + "</svg>"
    )


def _uri_icon(name, color="%237B86A0"):
    """CSS url() version of an icon, used inside inputs and selects."""
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' "
        "fill='none' stroke='" + color + "' stroke-width='2' "
        "stroke-linecap='round' stroke-linejoin='round'>"
        + LUCIDE[name]
        + "</svg>"
    )
    svg = svg.replace("<", "%3C").replace(">", "%3E")
    return 'url("data:image/svg+xml;utf8,' + svg + '")'


ICON_BRIEFCASE = _uri_icon("briefcase")
ICON_PIN = _uri_icon("map-pin")
ICON_USERS = _uri_icon("users")
ICON_LAPTOP = _uri_icon("laptop")
ICON_GLOBE = _uri_icon("globe")
ICON_MONEY = _uri_icon("banknote")


def apply_styles():
    p = THEME

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        html, body, .stApp, [data-testid="stAppViewContainer"], .main {{
            background: {p["page"]} !important;
            color: {p["text"]};
            font-family: Inter, sans-serif;
        }}

        [data-testid="stHeader"] {{
            background: transparent;
        }}

        [data-testid="stToolbarActions"],
        [data-testid="stMainMenu"],
        [data-testid="stAppDeployButton"],
        [data-testid="stDecoration"],
        #MainMenu,
        footer {{
            visibility: hidden;
        }}

        /* keep the sidebar open/close arrows usable */
        [data-testid="stExpandSidebarButton"],
        [data-testid="collapsedControl"],
        [data-testid="stSidebarCollapseButton"] {{
            visibility: visible !important;
            display: flex !important;
        }}

        [data-testid="stExpandSidebarButton"] *,
        [data-testid="collapsedControl"] *,
        [data-testid="stSidebarCollapseButton"] * {{
            color: {p["accent"]} !important;
        }}

        [data-testid="stSidebarCollapseButton"] * {{
            color: #D5DDF2 !important;
        }}

        .block-container {{
            max-width: 1400px;
            padding: 1.6rem 2.4rem 3rem;
        }}

        /* ================= Sidebar ================= */
        section[data-testid="stSidebar"][aria-expanded="true"] {{
            width: 272px !important;
            min-width: 272px !important;
        }}

        [data-testid="stSidebar"],
        [data-testid="stSidebar"] > div:first-child {{
            background: {p["sidebar"]} !important;
        }}

        [data-testid="stSidebar"] [data-testid="stSidebarHeader"] {{
            background: transparent;
            padding-bottom: 0;
        }}

        [data-testid="stSidebar"] .block-container,
        [data-testid="stSidebarUserContent"] {{
            padding-top: 1.4rem;
        }}

        [data-testid="stSidebar"] hr {{
            border-color: rgba(255,255,255,.10);
            margin: 1.1rem 0;
        }}

        .brand {{
            display: flex;
            align-items: center;
            gap: 13px;
            padding: 4px 4px 2px;
        }}

        .brand-mark {{
            width: 46px;
            height: 46px;
            flex-shrink: 0;
            border-radius: 13px;
            background: linear-gradient(135deg, #7C5CFF 0%, #3F6BFF 100%);
            display: flex;
            align-items: center;
            justify-content: center;
        }}

        .brand-mark svg {{
            width: 26px;
            height: 26px;
        }}

        .brand-title {{
            color: #FFFFFF;
            font-size: 1.08rem;
            font-weight: 800;
            line-height: 1.2;
            letter-spacing: -0.01em;
        }}

        .brand-subtitle {{
            color: #9FB0D0;
            font-size: .76rem;
            font-weight: 500;
            margin-top: 4px;
        }}

        [data-testid="stSidebar"] .stButton {{
            margin-bottom: 6px;
        }}

        [data-testid="stSidebar"] .stButton button {{
            background: transparent !important;
            color: #D5DDF2 !important;
            border: none !important;
            border-radius: 11px !important;
            min-height: 46px;
            padding: 0 16px !important;
            justify-content: flex-start !important;
            gap: 12px;
            box-shadow: none !important;
        }}

        [data-testid="stSidebar"] .stButton button * {{
            color: inherit !important;
        }}

        [data-testid="stSidebar"] .stButton button p {{
            font-size: .95rem;
            font-weight: 600;
            text-align: left !important;
        }}

        [data-testid="stSidebar"] .stButton button [data-testid="stIconMaterial"] {{
            font-size: 1.35rem;
        }}

        [data-testid="stSidebar"] .stButton button:hover {{
            background: rgba(255,255,255,.08) !important;
            color: #FFFFFF !important;
        }}

        [data-testid="stSidebar"] .stButton button[kind="primary"],
        [data-testid="stSidebar"] [data-testid="stBaseButton-primary"] {{
            background: {p["nav_active"]} !important;
            color: #FFFFFF !important;
        }}

        [data-testid="stSidebar"] [data-testid="stCaptionContainer"],
        [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {{
            color: #9FB0D0 !important;
            font-size: .8rem;
        }}

        .sidebar-spacer {{
            height: max(24px, calc(100vh - 560px));
        }}

        .sidebar-footer {{
            background: rgba(255,255,255,.07);
            border: 1px solid rgba(255,255,255,.08);
            color: #E7ECFA;
            padding: 12px 14px;
            border-radius: 12px;
            font-size: .82rem;
            font-weight: 600;
            margin-top: 12px;
            display: flex;
            align-items: center;
            gap: 10px;
        }}

        .sidebar-footer::before {{
            content: "";
            width: 9px;
            height: 9px;
            border-radius: 50%;
            background: #34D27B;
            box-shadow: 0 0 0 4px rgba(52,210,123,.18);
            flex-shrink: 0;
        }}

        /* ================= Page headings ================= */
        .hero {{
            background: transparent;
            border: none;
            padding: 4px 0 6px;
            margin-bottom: 18px;
        }}

        .hero h1 {{
            color: #172440;
            font-size: 2.05rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            margin: 0 0 8px;
            padding: 0;
        }}

        .hero p {{
            color: #68738B;
            margin: 0;
            font-size: .98rem;
        }}

        /* ================= Search Parameters card ================= */
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.search-heading) {{
            background: #FFFFFF !important;
            border: 1px solid {p["border"]} !important;
            border-radius: 16px !important;
            padding: 24px 26px 20px !important;
            box-shadow: 0 6px 22px rgba(30,35,80,.06);
        }}

        .search-heading {{
            display: flex;
            align-items: center;
            gap: 10px;
            font-size: 1.1rem;
            font-weight: 800;
            color: #172440;
            margin-bottom: 14px;
        }}

        .search-heading svg {{
            color: {p["accent"]};
        }}

        .stTextInput label,
        .stSelectbox label,
        .stRadio label {{
            color: #172440 !important;
            font-size: .84rem !important;
            font-weight: 650 !important;
        }}

        .stTextInput input {{
            height: 46px;
            border-radius: 10px;
            border: 1px solid #DCDDE8;
            background-color: #FFFFFF;
            color: #172440;
            font-size: .93rem;
        }}

        .stTextInput input:focus {{
            border-color: {p["accent"]};
            box-shadow: 0 0 0 3px rgba(91,63,214,.14);
        }}

        .stTextInput input::placeholder {{
            color: #9AA3B5;
        }}

        .stTextInput input:disabled {{
            -webkit-text-fill-color: #172440;
            opacity: 1;
            background-color: #F8F8FC;
        }}

        .stTextInput input[aria-label^="Job Role"],
        .stTextInput input[aria-label^="Location"],
        .stTextInput input[aria-label="Currency"] {{
            padding-left: 44px;
            background-repeat: no-repeat;
            background-position: 15px center;
            background-size: 18px 18px;
        }}

        .stTextInput input[aria-label^="Job Role"] {{
            background-image: {ICON_BRIEFCASE};
        }}

        .stTextInput input[aria-label^="Location"] {{
            background-image: {ICON_PIN};
        }}

        .stTextInput input[aria-label="Currency"] {{
            background-image: {ICON_MONEY};
        }}

        .stSelectbox [data-baseweb="select"] > div {{
            min-height: 46px;
            border-radius: 10px;
            border: 1px solid #DCDDE8;
            background-color: #FFFFFF;
            color: #172440;
            background-repeat: no-repeat;
            background-position: 15px center;
            background-size: 18px 18px;
            padding-left: 42px;
        }}

        div[data-baseweb="select"]:has(input[aria-label="Seniority Level"]) > div {{
            background-image: {ICON_USERS};
        }}

        div[data-baseweb="select"]:has(input[aria-label="Work Arrangement"]) > div {{
            background-image: {ICON_LAPTOP};
        }}

        div[data-baseweb="select"]:has(input[aria-label="Country"]) > div {{
            background-image: {ICON_GLOBE};
        }}

        /* ================= Buttons ================= */
        .stButton button,
        .stFormSubmitButton button,
        .stDownloadButton button {{
            border-radius: 10px !important;
            min-height: 44px;
            font-weight: 700 !important;
        }}

        .stButton button[kind="primary"],
        .stFormSubmitButton button[kind="primary"],
        .stFormSubmitButton button[kind="primaryFormSubmit"],
        [data-testid="stBaseButton-primary"],
        [data-testid="stBaseButton-primaryFormSubmit"] {{
            background: {p["accent"]} !important;
            color: #FFFFFF !important;
            border: none !important;
            min-height: 48px;
            font-size: .95rem;
        }}

        .stButton button[kind="primary"]:hover,
        .stFormSubmitButton button[kind="primary"]:hover,
        .stFormSubmitButton button[kind="primaryFormSubmit"]:hover,
        [data-testid="stBaseButton-primary"]:hover,
        [data-testid="stBaseButton-primaryFormSubmit"]:hover {{
            background: {p["accent_dark"]} !important;
        }}

        .stButton button[kind="primary"] *,
        .stFormSubmitButton button *,
        [data-testid="stBaseButton-primary"] *,
        [data-testid="stBaseButton-primaryFormSubmit"] * {{
            color: #FFFFFF !important;
        }}

        [data-testid="stDownloadButton"] button {{
            background: #FFFFFF !important;
            color: #2B2A6B !important;
            border: 1px solid #CFCBEA !important;
        }}

        [data-testid="stDownloadButton"] button * {{
            color: inherit !important;
        }}

        [data-testid="stDownloadButton"] button[kind="primary"],
        [data-testid="stDownloadButton"] [data-testid="stBaseButton-primary"] {{
            background: {p["accent"]} !important;
            color: #FFFFFF !important;
            border: none !important;
        }}

        /* ================= Clarification ================= */
        .clarification {{
            background: linear-gradient(110deg, #EFECFF, #FFFFFF);
            border: 1px solid #E2DDF8;
            border-radius: 15px;
            padding: 18px 20px;
            margin: 18px 0 10px;
            color: #172440;
        }}

        .clarification-title {{
            display: flex;
            align-items: center;
            gap: 9px;
            color: #172440;
            font-weight: 800;
            font-size: 1.02rem;
            margin-bottom: 7px;
        }}

        .clarification-title svg {{
            color: {p["accent"]};
        }}

        /* ================= Report ================= */
        .report-heading {{
            display: flex;
            align-items: center;
            gap: 10px;
            color: #172440;
            font-size: 1.2rem;
            font-weight: 800;
        }}

        .report-heading svg {{
            color: {p["accent"]};
        }}

        .report-pill {{
            background: #DDF5E3;
            color: #1E7F43;
            font-size: .68rem;
            font-weight: 700;
            letter-spacing: .03em;
            padding: 5px 12px;
            border-radius: 999px;
        }}

        .metric-card {{
            background: white;
            border: 1px solid #E6E3F0;
            border-radius: 14px;
            padding: 16px 18px;
            min-height: 150px;
            box-shadow: 0 4px 14px rgba(30,35,80,.05);
        }}

        .metric-icon {{
            width: 38px;
            height: 38px;
            border-radius: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
        }}

        .metric-value {{
            color: #172440;
            font-size: 1.5rem;
            font-weight: 800;
            margin-top: 12px;
            line-height: 1.15;
            word-break: break-word;
        }}

        .metric-label {{
            color: #172440;
            font-size: .82rem;
            font-weight: 650;
            margin-top: 5px;
        }}

        .metric-caption {{
            color: #68738B;
            font-size: .73rem;
            margin-top: 2px;
        }}

        /* ================= Report Tabs ================= */
        [data-testid="stTabs"] button[data-baseweb="tab"] {{
            background-color: #172440 !important;
            color: #FFFFFF !important;
            font-weight: 700 !important;
            border-radius: 8px 8px 0 0 !important;
        }}

        /* Keep tab text white */
        [data-testid="stTabs"] button[data-baseweb="tab"] *,
        [data-testid="stTabs"] button[data-baseweb="tab"] p {{
            color: #FFFFFF !important;
        }}

        /* Selected tab */
        [data-testid="stTabs"] button[data-baseweb="tab"][aria-selected="true"] {{
            background-color: #172440 !important;
            border-bottom: 3px solid {p["accent"]} !important;
        }}

        /* No hover effect */
        [data-testid="stTabs"] button[data-baseweb="tab"]:hover {{
            background-color: #172440 !important;
            color: #FFFFFF !important;
            box-shadow: none !important;
        }}

        /* Remove default highlight */
        [data-baseweb="tab-highlight"] {{
            background-color: transparent !important;
        }}

        [data-baseweb="tab-border"] {{
            background-color: #172440 !important;
        }}

        /* ================= About panel ================= */
        .panel {{
            background: #FFFFFF;
            border: 1px solid {p["border"]};
            border-radius: 16px;
            padding: 22px 26px;
            box-shadow: 0 5px 18px rgba(30,35,80,.06);
            margin-bottom: 18px;
            color: #172440;
        }}

        .panel:empty {{
            display: none;
        }}

        .panel-heading {{
            font-size: 1.08rem;
            font-weight: 800;
            margin-bottom: 10px;
        }}

        hr {{
            border-color: #E6E3F0;
        }}

        @media (max-width: 900px) {{
            .block-container {{
                padding: 1rem;
            }}

            .hero h1 {{
                font-size: 1.5rem;
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


BRAND_MARK = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" stroke-width="2.6" '
    'stroke-linecap="round" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M5 20v-6M12 20V8M19 20v-9"/>'
    '<path d="M18.5 1.5l.8 1.9 1.9.8-1.9.8-.8 1.9-.8-1.9-1.9-.8 1.9-.8z" '
    'fill="#FFD36E" stroke="none"/></svg>'
)

SEARCH_ICON = icon_svg("search", 20)
INFO_ICON = icon_svg("info", 20)
CHART_ICON = icon_svg("bar-chart", 22)

METRIC_ICONS = {
    "▣": ("briefcase", "#2F5FD0", "#E8EFFF"),
    "%": ("percent", "#6D4AE0", "#EFEAFF"),
    "✦": ("star", "#D98A0B", "#FFF3DC"),
    "✓": ("shield-check", "#1E9A4D", "#E3F6EA"),
}


def static_bar_chart(
    frame, x, y, tooltip, horizontal=False, height=320, bar_size=None
):
    """
    Bar chart that does NOT react to the mouse wheel.

    st.bar_chart ships with built-in zoom/pan, so scrolling the page while
    the cursor is over a chart zooms the axes instead. A plain Altair chart
    with no .interactive() and no selection params has no zoom at all, so
    the wheel always scrolls the page.
    """
    bar_options = {
        "color": THEME["accent"],
        "cornerRadiusEnd": 4,
    }
    if bar_size is not None:
        bar_options["size"] = bar_size

    bar = alt.Chart(frame).mark_bar(**bar_options)

    if horizontal:
        bar = bar.encode(
            x=alt.X(
                f"{y}:Q",
                title=y,
                axis=alt.Axis(tickMinStep=1),
            ),
            y=alt.Y(f"{x}:N", sort="-x", title=None,
                    axis=alt.Axis(labelLimit=260)),
            tooltip=tooltip,
        )
    else:
        bar = bar.encode(
            x=alt.X(
                f"{x}:N",
                sort="-y",
                title=None,
                axis=alt.Axis(labelAngle=-45, labelLimit=140),
            ),
            y=alt.Y(f"{y}:Q", title=y),
            tooltip=tooltip,
        )

    return bar.properties(height=height)


def handle_graph_result(result):
    interruptions = result.get("__interrupt__", ())

    if interruptions:
        data = interruptions[0].value

        st.session_state.clarification_questions = (
            data.get("questions", [])
        )

        st.session_state.pending_clarification = True
        st.session_state.market_result = None

    else:
        st.session_state.clarification_questions = []
        st.session_state.pending_clarification = False
        st.session_state.market_result = result


def metric_card(label, value, caption, symbol):
    name, fg, bg = METRIC_ICONS.get(symbol, ("info", "#68738B", "#EEF0F6"))

    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-icon" style="background:{bg};color:{fg};">{icon_svg(name, 20)}</div>
            <div class="metric-value">{value}</div>
            <div class="metric-label">{label}</div>
            <div class="metric-caption">{caption}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def display_market_result(result):
    if result.get("no_results", False):
        st.warning(
            "No matching job postings were found after the "
            "allowed search attempts. Try a broader job title "
            "or a nearby location."
        )
        return

    if "analysis" not in result or "job_data" not in result:
        st.error("The research workflow did not return a complete result.")
        return

    analysis = result["analysis"]
    job_data = result["job_data"]

    jobs = job_data.get("jobs", [])
    relevant_jobs = job_data.get("relevant_jobs", [])

    relevant_ids = {
        str(job.get("job_id"))
        for job in relevant_jobs
        if job.get("job_id") is not None
    }

    report = render_market_report(result)

    st.markdown(
        f"""
        <div style="display:flex;justify-content:space-between;
                    align-items:center;margin:22px 0 14px;">
            <div class="report-heading">{CHART_ICON}Market Research Report</div>
            <span class="report-pill">LIVE JOB DATA</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    total = len(relevant_jobs)
    disclosed = int(analysis.get("disclosed_salary_count", 0) or 0)
    percentage = round(disclosed / total * 100) if total else 0

    skills = analysis.get("top_skills", [])
    top_skill = (
        skills[0].get("skill", "Not available")
        if skills else "Not available"
    )

    c1, c2, c3, c4 = st.columns(4, gap="small")

    with c1:
        metric_card(
            "Matching Jobs",
            f"{total:,}",
            "Relevant postings",
            "▣",
        )

    with c2:
        metric_card(
            "Pay Disclosed",
            f"{percentage}%",
            f"{disclosed} reported salary records",
            "%",
        )

    with c3:
        metric_card(
            "Top Skill",
            top_skill,
            "Most frequently identified",
            "✦",
        )

    with c4:
        metric_card(
            "Confidence",
            str(analysis.get("confidence", "low")).title(),
            "Evidence-based estimate",
            "✓",
        )

    summary_tab, skills_tab, salary_tab, outlook_tab = st.tabs(
        [
            "Market Summary",
            "Top Skills",
            "Compensation",
            "Hiring Outlook",
        ]
    )

    with summary_tab:
        left, right = st.columns([1.5, 1], gap="large")

        with left:
            st.markdown("#### Market Overview")

            st.write(
                analysis.get("market_summary")
                or "No market summary is available."
            )

            st.markdown("#### Demand Signals")

            signals = analysis.get("demand_signals", [])

            if signals:
                for signal in signals:
                    st.markdown(f"- {signal}")
            else:
                st.info("No demand signals were identified.")

        with right:
            st.markdown("#### Market Evidence")

            st.metric(
                "Unique Retrieved Postings",
                f"{len(jobs):,}",
            )

            st.metric(
                "Companies Identified",
                f"{len(analysis.get('companies', [])):,}",
            )

            st.caption(analysis.get("evidence_note", ""))

        st.markdown("#### Companies Identified")

        companies = analysis.get("companies", [])

        st.write(
            ", ".join(companies)
            if companies
            else "No company names were disclosed."
        )

    with skills_tab:
        skill_rows = [
            {
                "Skill": item.get("skill", "Not available"),
                "Postings": item.get("count", 0),
            }
            for item in skills
        ]

        if skill_rows:
            skill_df = (
                pd.DataFrame(skill_rows)
                .set_index("Skill")
            )

            st.altair_chart(
                static_bar_chart(
                    skill_df.reset_index(),
                    x="Skill",
                    y="Postings",
                    tooltip=["Skill", "Postings"],
                    horizontal=True,
                    height=max(240, 30 * len(skill_df)),
                ),
                width="stretch",
            )

            st.dataframe(
                skill_rows,
                width="stretch",
                hide_index=True,
            )
        else:
            st.info(
                "No skills could be reliably extracted "
                "from the available job descriptions."
            )

    with salary_tab:
        salary_rows = []

        for index, job in enumerate(relevant_jobs, start=1):
            low = job.get("salary_min")
            high = job.get("salary_max")

            if job.get("salary_is_predicted", False):
                continue

            if low is None and high is None:
                continue

            try:
                low = float(low)
                high = float(high)
            except (TypeError, ValueError):
                continue

            if low is not None and low < 0:
                continue

            if high is not None and high < 0:
                continue

            if low is not None and high is not None and high < low:
                continue

            salary_rows.append({
                "Posting": f"Posting {index}",
                "Company": job.get("company") or "Not available",
                "Minimum": low if low is not None else "Not available",
                "Maximum": high if high is not None else "Not available",
                "Currency": job.get("salary_currency") or "Not available",
            })

        st.markdown("#### Disclosed Salary Ranges")

        st.caption(
            "Only non-predicted postings with both salary bounds "
            "are charted. Pay periods and currency conversions "
            "are not inferred."
        )

        if salary_rows:
            st.dataframe(
                salary_rows,
                width="stretch",
                hide_index=True,
            )

            complete_salary_rows = [
                row for row in salary_rows
                if isinstance(row["Minimum"], (int, float))
                and isinstance(row["Maximum"], (int, float))
            ]

            if complete_salary_rows:
                midpoint_data = pd.DataFrame([
                    {
                        "Posting": row["Posting"],
                        "Reported Range Midpoint": (
                            row["Minimum"] + row["Maximum"]
                        ) / 2,
                    }
                    for row in complete_salary_rows
                ]).set_index("Posting")

                salary_chart_df = pd.DataFrame(complete_salary_rows).merge(
                    midpoint_data.reset_index(),
                    on="Posting",
                )

                st.altair_chart(
                    static_bar_chart(
                        salary_chart_df,
                        x="Posting",
                        y="Reported Range Midpoint",
                        tooltip=[
                            "Posting",
                            "Company",
                            "Minimum",
                            "Maximum",
                            "Reported Range Midpoint",
                            "Currency",
                        ],
                        height=340,
                        bar_size=36,
                    ),
                    width="stretch",
                )
            else:
                st.info("No complete disclosed salary ranges are available for charting.")
        else:
            st.info(
                "No disclosed salary ranges are available."
            )

        st.write(
            f"Salary Currency: "
            f"{analysis.get('salary_currency', 'Not available')}"
        )

    with outlook_tab:
        st.markdown("#### Hiring Outlook")

        st.write(
            analysis.get("hiring_outlook")
            or "Unable to determine from the available evidence."
        )

        st.markdown("#### Hiring Recommendations")

        recommendations = analysis.get("recommendations", [])

        if recommendations:
            for recommendation in recommendations:
                st.markdown(f"- {recommendation}")
        else:
            st.info("No recommendations were generated.")

        limitations = analysis.get("limitations", [])

        if limitations:
            st.markdown("#### Limitations")

            for limitation in limitations:
                st.markdown(f"- {limitation}")

    with st.expander("Retrieved Job Postings"):
        if jobs:
            rows = []

            for job in jobs:
                rows.append({
                    "Title": job.get("title") or "Not available",
                    "Company": job.get("company") or "Not available",
                    "Location": job.get("location") or "Not available",
                    "Salary Min": (
                        job.get("salary_min")
                        if job.get("salary_min") is not None
                        else "Not available"
                    ),
                    "Salary Max": (
                        job.get("salary_max")
                        if job.get("salary_max") is not None
                        else "Not available"
                    ),
                    "Currency": job.get("salary_currency") or "Not available",
                    "Predicted": bool(
                        job.get("salary_is_predicted", False)
                    ),
                    "Relevant": (
                        "Yes"
                        if str(job.get("job_id")) in relevant_ids
                        else "No"
                    ),
                })
            
            rows = pd.DataFrame(rows)

            for column in ["Salary Min", "Salary Max"]:
                if column in rows.columns:
                    rows[column] = rows[column].apply(
                        lambda value: (
                            "Not available"
                            if pd.isna(value) or value is None
                            else str(value)
                        )
                    )

            st.dataframe(
                rows,
                width="stretch",
                hide_index=True,
            )
        else:
            st.info("No individual job postings were returned.")

    download1, download2 = st.columns(2)

    with download1:
        st.download_button(
            "Download JSON",
            data=json.dumps(result, indent=2, default=str),
            file_name="market_results.json",
            mime="application/json",
            width="stretch",
            icon=":material/download:",
        )

    with download2:
        st.download_button(
            "Download Markdown",
            data=report,
            file_name="market_brief.md",
            mime="text/markdown",
            width="stretch",
            type="primary",
            icon=":material/download:",
        )


apply_styles()


with st.sidebar:
    st.markdown(
        f"""
        <div class="brand">
            <div class="brand-mark">{BRAND_MARK}</div>
            <div>
                <div class="brand-title">Talent Market<br>Scout</div>
                <div class="brand-subtitle">Talent market intelligence</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.divider()

    for page, label, nav_icon in [
        ("Home", "Home", ":material/home:"),
        ("Reports", "Reports", ":material/bar_chart:"),
        ("About", "About", ":material/info:"),
    ]:
        if st.button(
            label,
            key=f"nav_{page}",
            icon=nav_icon,
            width="stretch",
            type=(
                "primary"
                if st.session_state.active_page == page
                else "secondary"
            ),
        ):
            st.session_state.active_page = page
            st.rerun()

    st.markdown('<div class="sidebar-spacer"></div>', unsafe_allow_html=True)

    st.divider()

    st.caption("Data source: Adzuna")

    st.markdown(
        '<div class="sidebar-footer">Powered by Joveo</div>',
        unsafe_allow_html=True,
    )


if st.session_state.active_page == "About":

    st.markdown(
        """
        <div class="hero">
            <h1>About Talent Market Scout</h1>
            <p>
                AI-powered talent market intelligence grounded
                in real job-posting evidence.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="panel">
            <div class="panel-heading">Research Methodology</div>
            <p>
                Talent Market Scout searches job postings,
                filters results for role relevance, and
                summarizes hiring demand, frequently
                mentioned skills, compensation evidence,
                and hiring outlook.
            </p>
            <p>
                Results depend on the availability and
                quality of listings returned by the data
                provider. Salary figures are not converted
                to a different pay period.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


elif st.session_state.active_page == "Reports":

    st.markdown(
        """
        <div class="hero">
            <h1>Market Reports</h1>
            <p>
                Review the latest talent-market research
                generated in this session.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.session_state.market_result is not None:
        display_market_result(st.session_state.market_result)
    else:
        st.info("No report is available yet. Start a search from Home.")


else:

    st.markdown(
        """
        <div class="hero">
            <h1>Discover your talent market</h1>
            <p>
                Get real job insights, understand hiring demand
                and explore salary trends and top skills.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    
    with st.container(border=True):
        st.markdown(
            f'<div class="search-heading">{SEARCH_ICON}'
            "Search Parameters</div>",
            unsafe_allow_html=True,
        )

        col1, col2 = st.columns(2, gap="medium")

        with col1:
            role = st.text_input(
                "Job Role *",
                placeholder="e.g. Data Analyst",
            )

        with col2:
            location = st.text_input(
                "Location *",
                placeholder="e.g. Bengaluru, India",
            )

        col3, col4 = st.columns(2, gap="medium")

        with col3:
            seniority = st.selectbox(
                "Seniority Level",
                [
                    "All levels",
                    "Entry level",
                    "Mid level",
                    "Senior",
                    "Lead",
                    "Director",
                ],
                key="seniority_select",
            )

        with col4:
            country = st.selectbox(
                "Country",
                ["India", "United States"],
                key="country_select",
            )

        col5, col6 = st.columns(2, gap="medium")
        with col5:
            currency = "INR" if country == "India" else "USD"
            st.text_input(
                "Currency",
                value=currency,
                disabled=True,
                key=f"currency_display_{country}",
            )

        submitted = st.button(
            "Generate Market Brief",
            type="primary",
            width="stretch",
            icon=":material/auto_awesome:",
        )

    if submitted:

        if not role.strip() or not location.strip():
            st.warning(
                "Please enter both a job role and a location."
            )

        else:
            st.session_state.market_result = None
            st.session_state.pending_clarification = False
            st.session_state.clarification_questions = []

            st.session_state.thread_id = str(uuid.uuid4())

            initial_state = {
                "role": role.strip(),
                "country": "in" if country == "India" else "us",
                "location": location.strip(),
                "seniority": seniority,
                "work_arrangement": "Any",
                "currency": currency,
                "search_retry_count": 0,
                "clarification_attempts": 0,
            }

            config = {
                "configurable": {
                    "thread_id": st.session_state.thread_id,
                }
            }

            try:
                with st.spinner(
                    "Researching job postings and preparing your market brief..."
                ):
                    result = scout_graph.invoke(
                        initial_state,
                        config=config,
                    )

                handle_graph_result(result)

            except Exception as exc:
                st.error(f"Market research failed: {exc}")

    if st.session_state.pending_clarification:

        st.markdown(
            f"""
            <div class="clarification">
                <div class="clarification-title">
                    {INFO_ICON}A little more detail needed
                </div>
                Please clarify your request so the research
                focuses on the right talent market.
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.form("clarification_form"):

            answers = {}

            for question in st.session_state.clarification_questions:
                field = question["field"]
                answer_key = f"answer_{st.session_state.thread_id}_{field}"
                options = question.get("options")

                if options:
                    answers[field] = st.radio(
                        question["question"],
                        options,
                        horizontal=True,
                        key=answer_key,
                    )
                else:
                    answers[field] = st.text_input(
                        question["question"],
                        key=answer_key,
                    )

            _, button_col = st.columns([3, 1])

            with button_col:
                continue_search = st.form_submit_button(
                    "Continue Research  →",
                    type="primary",
                    width="stretch",
                )

        if continue_search:

            config = {
                "configurable": {
                    "thread_id": st.session_state.thread_id,
                }
            }

            try:
                with st.spinner("Resuming market research..."):

                    result = scout_graph.invoke(
                        Command(resume=answers),
                        config=config,
                    )

                handle_graph_result(result)

            except Exception as exc:
                st.error(f"Unable to resume market research: {exc}")

    if st.session_state.market_result is not None:

        st.markdown('<div class="panel">', unsafe_allow_html=True)

        display_market_result(
            st.session_state.market_result
        )

        st.markdown("</div>", unsafe_allow_html=True)