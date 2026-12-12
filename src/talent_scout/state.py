
from typing import TypedDict, Any


class ScoutState(TypedDict, total=False):
    role: str
    country: str
    location: str

    job_data: dict[str, Any]
    analysis: dict[str, Any]

    error: str
