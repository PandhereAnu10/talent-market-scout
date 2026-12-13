
import json
import sys
import uuid
from collections import Counter
from pathlib import Path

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
    "page": "#F5F3FF",
    "surface": "#FFFFFF",
    "soft": "#EFECFF",
    "text": "#172440",
    "muted": "#68738B",
    "border": "#E6E3F0",
    "accent": "#2563EB",
    "accent_dark": "#1D4ED8",
    "sidebar": "#172541",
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


def apply_styles():
    p = THEME

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        .stApp {{
            background: {p["page"]};
            color: {p["text"]};
            font-family: Inter, sans-serif;
        }}

        [data-testid="stHeader"] {{
            background: transparent;
        }}

        .block-container {{
            max-width: 1450px;
            padding: 1.5rem 2rem 3rem;
        }}

        [data-testid="stSidebar"] {{
            background: {p["sidebar"]};
        }}

        [data-testid="stSidebar"] * {{
            color: #FFFFFF;
        }}

        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {{
            color: #C8D2E5;
        }}

        .brand {{
            padding: 12px 8px 24px;
        }}

        .brand-title {{
            color: white;
            font-size: 1.3rem;
            font-weight: 800;
            line-height: 1.2;
            margin-top: 15px;
        }}

        .brand-subtitle {{
            color: #C8D2E5;
            font-size: .82rem;
            line-height: 1.5;
            margin-top: 8px;
        }}

        .sidebar-footer {{
            background: rgba(255,255,255,.09);
            color: white;
            padding: 13px;
            border-radius: 12px;
            font-size: .8rem;
            margin-top: 30px;
        }}

        .hero {{
            background: linear-gradient(110deg, #EFECFF, #FFFFFF);
            border: 1px solid {p["border"]};
            border-radius: 18px;
            padding: 27px 30px;
            margin-bottom: 20px;
        }}

        .hero h1 {{
            color: #172440;
            font-size: 1.9rem;
            font-weight: 800;
            margin: 0 0 10px;
        }}

        .hero p {{
            color: #68738B;
            margin: 0;
            font-size: .94rem;
        }}

        .search-card {{
            background: #FFFFFF;
            border: 1px solid {p["border"]};
            border-radius: 16px;
            padding: 20px 22px 10px;
            box-shadow: 0 5px 18px rgba(30,35,80,.06);
            margin-bottom: 18px;
        }}

        .search-heading {{
            font-size: 1.08rem;
            font-weight: 800;
            color: #172440;
            margin-bottom: 15px;
        }}

        .stTextInput label,
        .stSelectbox label {{
            color: #172440 !important;
            font-size: .84rem !important;
            font-weight: 650 !important;
        }}

        .stTextInput input {{
            height: 43px;
            border-radius: 9px;
            border: 1px solid #DCDDE8;
            background: #FFFFFF;
            color: #172440;
        }}

        .stSelectbox [data-baseweb="select"] > div {{
            min-height: 43px;
            border-radius: 9px;
            border: 1px solid #DCDDE8;
            background: #FFFFFF;
            color: #172440;
        }}

        .stButton button,
        .stFormSubmitButton button {{
            border-radius: 9px !important;
            min-height: 42px;
            font-weight: 700 !important;
        }}

        .stFormSubmitButton button[kind="primary"] {{
            background: #2563EB !important;
            color: #FFFFFF !important;
            border: none !important;
            border-radius: 10px !important;
            min-height: 43px;
            font-size: 0.9rem;
            font-weight: 700;
        }}

        .stFormSubmitButton button[kind="primary"]:hover {{
            background: #1D4ED8 !important;
        }}

        [data-testid="stSidebar"] .stButton button {{
            background: transparent !important;
            color: #E8EDFA !important;
            border: 1px solid transparent !important;
            text-align: left !important;
        }}

        [data-testid="stSidebar"] .stButton button:hover {{
            background: rgba(255,255,255,.10) !important;
            border-color: rgba(255,255,255,.15) !important;
        }}

        .clarification {{
            background: linear-gradient(110deg, #EFECFF, #FFFFFF);
            border: 1px solid #E2DDF8;
            border-radius: 15px;
            padding: 18px 20px;
            margin: 17px 0;
        }}

        .clarification-title {{
            color: #172440;
            font-weight: 800;
            font-size: 1rem;
            margin-bottom: 7px;
        }}

        .metric-card {{
            background: white;
            border: 1px solid #E6E3F0;
            border-radius: 13px;
            padding: 15px;
            min-height: 105px;
            box-shadow: 0 4px 14px rgba(30,35,80,.05);
        }}

        .metric-label {{
            color: #68738B;
            font-size: .78rem;
            font-weight: 650;
        }}

        .metric-value {{
            color: #172440;
            font-size: 1.45rem;
            font-weight: 800;
            margin-top: 8px;
        }}

        .metric-caption {{
            color: #68738B;
            font-size: .73rem;
            margin-top: 4px;
        }}

        [data-testid="stTabs"] button {{
            font-weight: 700;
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

TELESCOPE = """
<svg viewBox="0 0 100 100" width="60" height="60"
     xmlns="http://www.w3.org/2000/svg">
  <g fill="none" stroke="#F6F2FF" stroke-width="5"
     stroke-linecap="round" stroke-linejoin="round">
    <path d="M18 37 L61 18 L73 38 L30 57 Z"/>
    <path d="M29 57 L43 78 M57 44 L47 77 M39 78 L62 78"/>
    <path d="M18 37 L13 28 L57 9 L61 18"/>
    <path d="M69 24 L80 18 M75 38 L86 34"/>
  </g>
  <path d="M80 9 L83 17 L91 20 L83 23 L80 31
           L77 23 L69 20 L77 17 Z" fill="#F3C96B"/>
</svg>
"""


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
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-label">{symbol} &nbsp; {label}</div>
            <div class="metric-value">{value}</div>
            <div class="metric-caption">{caption}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def display_market_result(result):
    if result.get("no_results", False):
        st.warning(
            "No matching job postings were found after the "
            "allowed search revisions. Try another role or location."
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
        """
        <div style="display:flex;justify-content:space-between;
                    align-items:center;margin:5px 0 15px;">
            <div class="report-heading">Market Research Report</div>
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

            st.bar_chart(
                skill_df,
                y="Postings",
                use_container_width=True,
            )

            st.dataframe(
                skill_rows,
                use_container_width=True,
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

            if (
                job.get("salary_is_predicted", False)
                or low is None
                or high is None
            ):
                continue

            try:
                low = float(low)
                high = float(high)
            except (TypeError, ValueError):
                continue

            if low < 0 or high < low:
                continue

            salary_rows.append({
                "Posting": f"Posting {index}",
                "Company": job.get("company") or "Not available",
                "Minimum": low,
                "Maximum": high,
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
                use_container_width=True,
                hide_index=True,
            )

            midpoint_data = pd.DataFrame([
                {
                    "Posting": row["Posting"],
                    "Reported Range Midpoint": (
                        row["Minimum"] + row["Maximum"]
                    ) / 2,
                }
                for row in salary_rows
            ]).set_index("Posting")

            st.bar_chart(
                midpoint_data,
                y="Reported Range Midpoint",
                use_container_width=True,
            )
        else:
            st.info(
                "No complete disclosed salary ranges "
                "are available for charting."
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

            st.dataframe(
                rows,
                use_container_width=True,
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
            use_container_width=True,
        )

    with download2:
        st.download_button(
            "Download Markdown",
            data=report,
            file_name="market_brief.md",
            mime="text/markdown",
            use_container_width=True,
        )


apply_styles()


with st.sidebar:
    st.markdown(
        f"""
        <div class="brand">
            <div class="brand-icon">{TELESCOPE}</div>
            <div class="brand-title">Talent<br>Market Scout</div>
            <div class="brand-subtitle">
                AI-powered talent<br>market intelligence
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.divider()

    for page, label in [
        ("Home", "⌂   Home"),
        ("Reports", "▤   Reports"),
        ("About", "ⓘ   About"),
    ]:
        if st.button(
            label,
            key=f"nav_{page}",
            use_container_width=True,
            type=(
                "primary"
                if st.session_state.active_page == page
                else "secondary"
            ),
        ):
            st.session_state.active_page = page
            st.rerun()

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
            '<div class="search-heading">Search Parameters</div>',
            unsafe_allow_html=True,
        )

        with st.container(border=True):
            with st.form("market_search", border=False):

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
                    )

                with col4:
                    work_arrangement = st.selectbox(
                        "Work Arrangement",
                        ["Any", "On-site", "Hybrid", "Remote"],
                    )

                col5, col6 = st.columns(2, gap="medium")

                with col5:
                    country = st.selectbox(
                        "Country",
                        ["India", "United States"],
                    )

                with col6:
                    currency = "INR" if country == "India" else "USD"
                    st.text_input(
                        "Currency",
                        value=currency,
                        disabled=True,
                    )

                left, center, right = st.columns([1, 2, 1])

                with center:
                    submitted = st.form_submit_button(
                        "Generate Market Brief",
                        type="primary",
                        use_container_width=True,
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
            """
            <div class="clarification">
                <div class="clarification-title">
                    A little more detail needed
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

                answers[field] = st.text_input(
                    question["question"],
                    key=f"answer_{st.session_state.thread_id}_{field}",
                )

            continue_search = st.form_submit_button(
                "Continue Research",
                type="primary",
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
