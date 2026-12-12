
def render_market_report(state: dict) -> str:
    analysis = state["analysis"]
    jobs = state["job_data"]["jobs"]

    lines = [
        "# Talent Market Scout — Market Brief",
        "",
        f"**Role:** {state['role']}",
        f"**Location:** {state['location']}",
        f"**Country:** {state['country'].upper()}",
        "",
        "## Market Overview",
        "",
        f"- Total matching postings: {analysis['total_postings']}",
        f"- Unique postings fetched: {analysis['unique_postings']}",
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

    lines.extend([
        "",
        "## Evidence and Limitations",
        "",
        analysis["evidence_note"],
        "",
        "The fetched postings are a sample of available listings, "
        "not a complete measure of the talent supply or hiring market.",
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
