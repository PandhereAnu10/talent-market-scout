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

    # Adzuna does not expose a structured seniority/work-arrangement
    # filter in this integration. Keep the search broad; seniority is
    # inferred from returned titles/descriptions in the graph.
    result = client.search_jobs(
        country=country,
        what=role,
        where=location,
        results_per_page=results_per_page,
        max_pages=1,
    )

    return result.model_dump()