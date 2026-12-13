
def render_market_report(state: dict) -> str:
    analysis = state["analysis"]
    job_data = state["job_data"]
    jobs = job_data.get("relevant_jobs", [])

    lines = [
        "# Talent Market Scout — Market Brief",
        "",
        f"**Role:** {state['role']}",
        f"**Location:** {state['location']}",
        f"**Country:** {state['country'].upper()}",
        "",
        "## Market Overview",
        "",
        f"- Relevant postings retrieved: {analysis['unique_postings']}",
        f"- Combined search-result count (may overlap): "
        f"{analysis.get('search_result_count', 0)}",
        f"- All unique postings retrieved: {len(job_data['jobs'])}",
        f"- Companies identified: {len(analysis['companies'])}",
        "",
        "## Compensation",
        "",
        f"- Salary currency: {analysis['salary_currency']}",
        f"- Disclosed salary records: {analysis['disclosed_salary_count']}",
        f"- Predicted salary records excluded: {analysis['predicted_salary_count']}",
        f"- Median disclosed salary midpoint/value: "
        f"{analysis['median_salary'] if analysis['median_salary'] is not None else 'Insufficient salary data'}",
        "",
        "## Frequently Mentioned Skills",
        "",
    ]

    if analysis["top_skills"]:
        for item in analysis["top_skills"]:
            lines.append(
                f"- {item['skill']}: {item['count']} postings"
            )
    else:
        lines.append("- No matching skills identified.")

    lines.extend([
        "",
        "## Companies",
        "",
    ])

    for company in analysis["companies"]:
        lines.append(f"- {company}")

    if analysis.get("market_summary"):
        lines.extend(["", "## AI Market Assessment", "", analysis["market_summary"]])

    for heading, key in [
        ("Demand Signals", "demand_signals"),
        ("Key Market Insights", "key_insights"),
        ("Hiring Recommendations", "recommendations"),
    ]:
        items = analysis.get(key, [])
        if items:
            lines.extend(["", f"## {heading}", ""])
            lines.extend(f"- {item}" for item in items)

    if analysis.get("hiring_outlook"):
        lines.extend(["", "## Hiring Outlook", "", analysis["hiring_outlook"]])

    lines.extend([
        "",
        "## Evidence and Limitations",
        "",
        analysis["evidence_note"],
        f"AI assessment confidence: {analysis.get('confidence', 'low').title()}.",
        "",
        "The fetched postings are a sample of available listings, "
        "not a complete measure of the talent supply or hiring market.",
        f"- {len(job_data['jobs'])} unique postings were retrieved across "
        f"the title searches; {len(jobs)} were retained as relevant to "
        f"the requested role.",
        *[f"- {item}" for item in analysis.get("limitations", [])],
        "",
        "## Job Evidence",
        "",
    ])

    for job in jobs[:10]:
        lines.append(
            f"- **{job['title']}** — "
            f"{job.get('company') or 'Company not disclosed'} "
            f"({job.get('location') or 'Location not disclosed'})"
        )

    return "\n".join(lines)
