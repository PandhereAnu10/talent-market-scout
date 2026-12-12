
import json
from collections import Counter

import pandas as pd
import streamlit as st

from talent_scout.graph import scout_graph
from talent_scout.render import render_market_report


st.set_page_config(
    page_title="Talent Market Scout",
    layout="wide",
)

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

if submitted:
    if not role.strip() or not location.strip():
        st.warning("Please enter both a job role and location.")

    else:
        country_code = "in" if country == "India" else "us"

        initial_state = {
            "role": role.strip(),
            "country": country_code,
            "location": location.strip(),
        }

        try:
            with st.spinner("Searching jobs and analysing the market..."):
                result = scout_graph.invoke(initial_state)

            report = render_market_report(result)
            analysis = result["analysis"]
            job_data = result["job_data"]
            jobs = job_data.get("jobs", [])

            st.success("Market research completed!")

            # Market overview
            st.subheader("Market Overview")

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Total matching postings",
                analysis["total_postings"],
            )

            col2.metric(
                "Unique postings fetched",
                analysis["unique_postings"],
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
                st.markdown("**Companies in Retrieved Postings**")

                company_counts = Counter(
                    job["company"] or "Unknown"
                    for job in jobs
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

            for index, job in enumerate(jobs, start=1):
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
                        "Company": job.get("company") or "Unknown",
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

            # Retrieved postings
            st.subheader("Retrieved Job Postings")

            if jobs:
                st.dataframe(
                    [
                        {
                            "Title": job["title"],
                            "Company": job["company"],
                            "Location": job["location"],
                            "Currency": job["salary_currency"],
                            "Salary Min": job["salary_min"],
                            "Salary Max": job["salary_max"],
                            "Predicted Salary": job["salary_is_predicted"],
                        }
                        for job in jobs
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.info("No individual job postings were returned.")

        except Exception as exc:
            st.error(f"Market research failed: {exc}")
