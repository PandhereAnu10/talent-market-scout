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
        f"**Seniority Level:** {state['seniority']}",
        f"**Currency:** {state['currency']}",
        "",
    ]

    clarification_questions = state.get(
        "clarification_questions", []
    )
    clarification_answers = state.get(
        "clarification_answers", {}
    )

    if clarification_questions:
        lines.extend([
            "## Clarification History",
            "",
        ])

        for question in clarification_questions:
            field = question.get("field", "")
            question_text = question.get("question", "")
            answer = clarification_answers.get(field)

            lines.extend([
                f"**Question:** {question_text}",
                f"**Answer:** {answer or 'Not provided'}",
                "",
            ])
    else:
        lines.extend([
            "## Clarification History",
            "",
            "No clarification was required.",
            "",
        ])

    lines.extend([
        "## Market Overview",
        "",
        f"- Relevant postings retrieved: {analysis['unique_postings']}",
        (
            "- Combined search-result count (may overlap): "
            f"{analysis.get('search_result_count', 0)}"
        ),
        (
            "- Unique postings retrieved across title searches: "
            f"{len(job_data.get('jobs', []))}"
        ),
        f"- Companies identified: {len(analysis['companies'])}",
        "",
        "## Compensation",
        "",
        f"- Salary currency: {analysis['salary_currency']}",
        (
            "- Disclosed salary records: "
            f"{analysis['disclosed_salary_count']}"
        ),
        (
            "- Predicted salary records excluded: "
            f"{analysis['predicted_salary_count']}"
        ),
        (
            "- Median reported salary midpoint/value: "
            f"{analysis['median_salary'] if analysis['median_salary'] is not None else 'Insufficient salary data'}"
        ),
        (
            "- Pay period: Not assumed; the source does not "
            "consistently provide a comparable pay period."
        ),
        "",
        "## Frequently Mentioned Skills",
        "",
    ])

    if analysis.get("top_skills"):
        for item in analysis["top_skills"]:
            lines.append(
                f"- {item['skill']}: {item['count']} postings"
            )
    else:
        lines.append(
            "- No skills could be reliably extracted from the available descriptions."
        )

    lines.extend([
        "",
        "## Companies",
        "",
    ])

    lines.extend(
        f"- {company}"
        for company in analysis["companies"]
    )

    if analysis.get("market_summary"):
        lines.extend([
            "",
            "## AI Market Assessment",
            "",
            analysis["market_summary"],
        ])

    sections = [
        ("Demand Signals", "demand_signals"),
        ("Key Market Insights", "key_insights"),
        ("Hiring Recommendations", "recommendations"),
    ]

    for heading, key in sections:
        items = analysis.get(key, [])

        if items:
            lines.extend([
                "",
                f"## {heading}",
                "",
            ])

            lines.extend(
                f"- {item}"
                for item in items
            )

    if analysis.get("hiring_outlook"):
        lines.extend([
            "",
            "## Hiring Outlook",
            "",
            analysis["hiring_outlook"],
        ])

    lines.extend([
        "",
        "## Evidence and Limitations",
        "",
        analysis["evidence_note"],
        (
            "AI assessment confidence: "
            f"{analysis.get('confidence', 'low').title()}."
        ),
        "",
        (
            "The fetched postings are a sample of available "
            "listings, not a complete measure of the talent "
            "supply or hiring market."
        ),
        (
            f"- {len(job_data.get('jobs', []))} unique postings "
            "were retrieved across title searches; "
            f"{len(jobs)} were retained as relevant."
        ),
    ])

    lines.extend(
        f"- {item}"
        for item in analysis.get("limitations", [])
    )

    lines.extend([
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