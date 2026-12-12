
from statistics import median

from talent_scout.schemas import JobSearchResult, MarketAnalysis


SKILL_KEYWORDS = [
    "python",
    "sql",
    "excel",
    "power bi",
    "tableau",
    "machine learning",
    "deep learning",
    "pytorch",
    "tensorflow",
    "aws",
    "azure",
    "communication",
    "data analysis",
]


def analyze_market(result: JobSearchResult) -> MarketAnalysis:
    jobs = result.jobs

    companies = sorted(
        {
            job.company
            for job in jobs
            if job.company
        }
    )

    disclosed_salaries = [
        (job.salary_min + job.salary_max) / 2
        if job.salary_min is not None and job.salary_max is not None
        else job.salary_min if job.salary_min is not None
        else job.salary_max
        for job in jobs
        if not job.salary_is_predicted
        and (
            job.salary_min is not None
            or job.salary_max is not None
        )
    ]

    predicted_count = sum(
        1 for job in jobs if job.salary_is_predicted
    )

    skill_counts = {}

    for job in jobs:
        description = (job.description or "").lower()
        title = job.title.lower()
        text = f"{title} {description}"

        for skill in SKILL_KEYWORDS:
            if skill in text:
                skill_counts[skill] = skill_counts.get(skill, 0) + 1

    top_skills = [
        {"skill": skill, "count": count}
        for skill, count in sorted(
            skill_counts.items(),
            key=lambda item: item[1],
            reverse=True,
        )[:10]
    ]

    return MarketAnalysis(
        total_postings=result.total_available,
        unique_postings=result.unique_count,
        companies=companies[:10],
        disclosed_salary_count=len(disclosed_salaries),
        predicted_salary_count=predicted_count,
        median_salary=(
            round(median(disclosed_salaries), 2)
            if disclosed_salaries else None
        ),
        salary_currency=(
            jobs[0].salary_currency
            if jobs else ("INR" if result.country == "IN" else "USD")
        ),
        top_skills=top_skills,
        evidence_note=(
            f"Analysis is based on {len(jobs)} fetched unique postings. "
            "Salary statistics exclude predicted and undisclosed salaries. "
            "Skill counts are keyword matches, not verified skill requirements."
        ),
    )
