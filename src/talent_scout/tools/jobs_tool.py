from langchain_core.tools import tool

from talent_scout.providers.adzuna import AdzunaClient


@tool
def search_jobs(
    country: str,
    role: str,
    location: str,
    results_per_page: int = 50,
) -> dict:
    """
    Search Adzuna for real job postings matching a role
    and location.
    """
    client = AdzunaClient()

    result = client.search_jobs(
        country=country,
        what=role,
        where=location,
        results_per_page=results_per_page,
        max_pages=1,
    )

    return result.model_dump()