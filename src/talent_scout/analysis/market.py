from collections import defaultdict
from statistics import median

from talent_scout.schemas import (
    JobSearchResult,
    MarketAnalysis,
)


def normalize_skill(skill: str) -> str:
    return " ".join(skill.strip().split())


def aggregate_skills(
    posting_skills: dict[str, list[str]],
    valid_posting_ids: set[str],
) -> list[dict[str, int | str]]:
    """
    Count extracted skills by unique posting.

    Each posting contributes at most once to a given skill.
    No predefined skill list is used.
    """
    counts = defaultdict(int)

    for posting_id, skills in posting_skills.items():
        if posting_id not in valid_posting_ids:
            continue

        unique_skills = {
            normalize_skill(skill).casefold()
            for skill in skills
            if isinstance(skill, str) and skill.strip()
        }

        for skill in unique_skills:
            counts[skill] += 1

    return [
        {
            "skill": skill,
            "count": count,
        }
        for skill, count in sorted(
            counts.items(),
            key=lambda item: (-item[1], item[0]),
        )[:15]
    ]


def analyze_market(
    result: JobSearchResult,
    top_skills: list[dict[str, int | str]] | None = None,
) -> MarketAnalysis:
    jobs = result.jobs

    companies = sorted({
        job.company
        for job in jobs
        if job.company
    })

    disclosed_salaries = []

    for job in jobs:
        if job.salary_is_predicted:
            continue

        if (
            job.salary_min is not None
            and job.salary_max is not None
        ):
            salary_value = (
                job.salary_min + job.salary_max
            ) / 2

        elif job.salary_min is not None:
            salary_value = job.salary_min

        elif job.salary_max is not None:
            salary_value = job.salary_max

        else:
            continue

        disclosed_salaries.append(salary_value)

    predicted_count = sum(
        1
        for job in jobs
        if job.salary_is_predicted
    )

    currency = (
        jobs[0].salary_currency
        if jobs
        else (
            "INR"
            if result.country.upper() == "IN"
            else "USD"
        )
    )

    return MarketAnalysis(
        total_postings=result.total_available,
        unique_postings=len(jobs),
        companies=companies[:10],
        disclosed_salary_count=len(disclosed_salaries),
        predicted_salary_count=predicted_count,
        median_salary=(
            round(median(disclosed_salaries), 2)
            if disclosed_salaries
            else None
        ),
        salary_currency=currency,
        top_skills=top_skills or [],
        evidence_note=(
            f"Deterministic metrics use {len(jobs)} unique "
            "relevant postings. Predicted and undisclosed "
            "salaries are excluded from salary calculations. "
            "Salary figures retain the values reported by "
            "the source; no pay-period conversion is assumed. "
            "Skills are extracted from the supplied job "
            "descriptions and counted by unique posting."
        ),
    )