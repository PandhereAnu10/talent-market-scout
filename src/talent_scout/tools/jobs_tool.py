from langchain_core.tools import tool

from talent_scout.providers.adzuna import AdzunaClient


@tool
def search_jobs(
    country: str,
    role: str,
    location: str,
    results_per_page: int = 50,
    seniority: str = "All levels",
    work_arrangement: str = "Any",
) -> dict:
    """
    Search Adzuna for real job postings matching a role
    and location.
    """
    client = AdzunaClient()

    query_terms = [role]
    if seniority and seniority != "All levels":
        query_terms.append(seniority)
    if work_arrangement and work_arrangement != "Any":
        query_terms.append(work_arrangement)

    result = client.search_jobs(
        country=country,
        what=" ".join(query_terms),
        where=location,
        results_per_page=results_per_page,
        max_pages=1,
    )

    return result.model_dump()