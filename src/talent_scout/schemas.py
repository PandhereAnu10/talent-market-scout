from pydantic import BaseModel, ConfigDict, Field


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


class SearchPlan(BaseModel):
    search_titles: list[str] = Field(min_length=1, max_length=5)
    rationale: str = Field(description="Brief explanation of title coverage")


class MarketInsights(BaseModel):
    market_summary: str
    demand_signals: list[str] = Field(default_factory=list)
    key_insights: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    hiring_outlook: str
    confidence: str = Field(description="One of: low, medium, high")
    limitations: list[str] = Field(default_factory=list)


class MarketAnalysis(BaseModel):
    total_postings: int = 0
    unique_postings: int = 0
    companies: list[str] = Field(default_factory=list)
    disclosed_salary_count: int = 0
    predicted_salary_count: int = 0
    search_result_count: int = 0
    median_salary: float | None = None
    salary_currency: str
    top_skills: list[dict[str, int | str]] = Field(default_factory=list)
    evidence_note: str
    market_summary: str = ""
    demand_signals: list[str] = Field(default_factory=list)
    key_insights: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    hiring_outlook: str = ""
    confidence: str = "low"
    limitations: list[str] = Field(default_factory=list)
