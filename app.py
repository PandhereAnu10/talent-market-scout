
import json
import uuid
from collections import Counter

import pandas as pd
import streamlit as st
from langgraph.types import Command

from talent_scout.graph import scout_graph
from talent_scout.render import render_market_report


st.set_page_config(
    page_title="Talent Market Scout",
    layout="wide",
)

# Initialize Streamlit session state
if "thread_id" not in st.session_state:
    st.session_state.thread_id = None

if "pending_clarification" not in st.session_state:
    st.session_state.pending_clarification = False

if "clarification_questions" not in st.session_state:
    st.session_state.clarification_questions = []

if "market_result" not in st.session_state:
    st.session_state.market_result = None


def handle_graph_result(result):
    """Store either a paused clarification or a completed graph result."""

    interruptions = result.get("__interrupt__", ())

    if interruptions:
        interrupt_data = interruptions[0].value

        st.session_state.clarification_questions = (
            interrupt_data.get("questions", [])
        )
        st.session_state.pending_clarification = True
        st.session_state.market_result = None

    else:
        st.session_state.pending_clarification = False
        st.session_state.clarification_questions = []
        st.session_state.market_result = result



def display_market_result(result):
    # Display the completed market report, charts and job evidence

    if result.get("no_results", False):
        st.warning(
            "No matching job postings were found, even after "
            "one revised search. Please try a different role or location."
        )
        return

    report = render_market_report(result)
    analysis = result["analysis"]
    job_data = result["job_data"]

    # All retrieved postings, including those not matching the role
    jobs = job_data.get("jobs", [])

    # Only relevant postings are used for market charts
    relevant_jobs = job_data.get("relevant_jobs", [])

    relevant_ids = {
        job.get("job_id")
        for job in relevant_jobs
    }

    st.success("Market research completed!")

    # Market overview
    st.subheader("Market Overview")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Relevant postings",
        len(relevant_jobs),
    )

    col2.metric(
        "Unique postings retrieved",
        len(jobs),
    )

    col3.metric(
        "Companies identified",
        len(analysis["companies"]),
    )

    st.divider()

    # Market charts
    st.subheader("Market Insights")

    chart_col1, chart_col2 = st.columns(2)

    # Skills chart
    with chart_col1:
        st.markdown("**Frequently Mentioned Skills**")

        skill_rows = [
            {
                "Skill": item["skill"],
                "Postings": item["count"],
            }
            for item in analysis.get("top_skills", [])
        ]

        if skill_rows:
            skill_df = pd.DataFrame(skill_rows).set_index("Skill")
            st.bar_chart(skill_df, y="Postings")
        else:
            st.info("No skill data available.")

    # Company chart
    with chart_col2:
        st.markdown("**Companies in Relevant Postings**")

        company_counts = Counter(
            job.get("company") or "Not available"
            for job in relevant_jobs
        )

        if company_counts:
            company_df = pd.DataFrame(
                [
                    {"Company": company, "Postings": count}
                    for company, count in company_counts.most_common(10)
                ]
            ).set_index("Company")

            st.bar_chart(company_df, y="Postings")
        else:
            st.info("No company data available.")

    # Salary chart
    st.markdown("**Disclosed Salary Evidence**")

    salary_rows = []

    for index, job in enumerate(relevant_jobs, start=1):
        if job.get("salary_is_predicted", False):
            continue

        salary_min = job.get("salary_min")
        salary_max = job.get("salary_max")

        available_values = [
            value
            for value in (salary_min, salary_max)
            if value is not None
        ]

        if available_values:
            midpoint = sum(available_values) / len(available_values)

            salary_rows.append({
                "Posting": f"Posting {index}",
                "Company": job.get("company") or "Not available",
                "Salary midpoint/value": midpoint,
            })

    if salary_rows:
        salary_df = pd.DataFrame(salary_rows).set_index("Posting")

        st.bar_chart(
            salary_df,
            y="Salary midpoint/value",
        )

        st.caption(
            "Only disclosed, non-predicted salary values are included. "
            "A single available salary bound is shown as that value."
        )
    else:
        st.info("No disclosed salary data available for charting.")

    st.divider()

    # Market report
    st.subheader("Market Brief")
    st.markdown(report)

    st.download_button(
        "Download Markdown Report",
        data=report,
        file_name="market_brief.md",
        mime="text/markdown",
    )

    st.download_button(
        "Download JSON Results",
        data=json.dumps(result, indent=2, default=str),
        file_name="market_results.json",
        mime="application/json",
    )

    st.divider()

    # All retrieved postings
    st.subheader("Retrieved Job Postings")

    if jobs:
        st.dataframe(
            [
                {
                    "Title": job.get("title") or "Not available",
                    "Company": job.get("company") or "Not available",
                    "Location": job.get("location") or "Not available",
                    "Currency": job.get("salary_currency") or "Not available",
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
                    "Predicted Salary": job.get("salary_is_predicted", False),
                    "Relevant to Request": (
                        "Yes" if job.get("job_id") in relevant_ids else "No"
                    ),
                }
                for job in jobs
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No individual job postings were returned.")


# Page header
st.title("Talent Market Scout")

st.caption(
    "Research real job postings and explore talent market insights."
)

with st.sidebar:
    st.header("About")

    st.write(
        "Talent Market Scout helps hiring teams understand "
        "job-market demand, compensation evidence and frequently "
        "mentioned skills."
    )

    st.divider()
    st.caption("Data source: Adzuna")


# Initial research form
st.subheader("Research a job market")

with st.form("market_search"):
    role = st.text_input(
        "Job role",
        placeholder="e.g. Data Analyst",
    )

    country = st.selectbox(
        "Country",
        options=["India", "United States"],
    )

    location = st.text_input(
        "Location",
        placeholder="e.g. Bangalore or New York",
    )

    submitted = st.form_submit_button(
        "Generate Market Brief",
        type="primary",
    )


# Start a new graph execution
if submitted:
    st.session_state.market_result = None
    st.session_state.pending_clarification = False
    st.session_state.clarification_questions = []

    thread_id = str(uuid.uuid4())
    st.session_state.thread_id = thread_id

    country_code = "in" if country == "India" else "us"

    initial_state = {
        "role": role.strip(),
        "country": country_code,
        "location": location.strip(),
    }

    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    try:
        with st.spinner("Understanding your research request..."):
            result = scout_graph.invoke(
                initial_state,
                config=config,
            )

        handle_graph_result(result)

    except Exception as exc:
        st.error(f"Market research failed: {exc}")


# Display clarification questions and resume the same execution
if st.session_state.pending_clarification:
    st.divider()
    st.subheader("Additional Information Required")

    st.write(
        "Please answer the following questions so I can "
        "continue the market research."
    )

    with st.form("clarification_form"):
        answers = {}

        for question in st.session_state.clarification_questions:
            field = question["field"]

            answers[field] = st.text_input(
                question["question"],
                key=f"answer_{st.session_state.thread_id}_{field}",
            )

        clarification_submitted = st.form_submit_button(
            "Continue Research",
            type="primary",
        )

    if clarification_submitted:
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


# Display the completed report
if st.session_state.market_result is not None:
    display_market_result(st.session_state.market_result)
