
from pydantic import BaseModel, ConfigDict, Field
from pydantic import BaseModel, Field

class JobPosting(BaseModel):
    # Normalized representation of a job posting

    model_config = ConfigDict(extra="ignore")

    job_id: str
    title: str
    company: str | None = None
    location: str | None = None
    country: str

    description: str | None = None

    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str
    salary_is_predicted: bool = False

    created_at: str | None = None
    category: str | None = None
    redirect_url: str | None = None

    source: str = "adzuna"


class JobSearchResult(BaseModel):
    # Normalized result of a job search

    country: str
    query: str
    location: str

    total_available: int = 0
    fetched_count: int = 0
    unique_count: int = 0
    pages_fetched: int = 0

    jobs: list[JobPosting] = Field(default_factory=list)


class MarketAnalysis(BaseModel):
    total_postings: int = 0
    unique_postings: int = 0
    companies: list[str] = Field(default_factory=list)
    disclosed_salary_count: int = 0
    predicted_salary_count: int = 0
    median_salary: float | None = None
    salary_currency: str
    top_skills: list[dict[str, int | str]] = Field(default_factory=list)
    evidence_note: str
