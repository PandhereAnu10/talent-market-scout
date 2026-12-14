from typing import Annotated, Any, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class ScoutState(TypedDict, total=False):
    role: str
    country: str
    location: str
    seniority: str
    work_arrangement: str
    currency: str

    clarification_needed: bool
    clarification_questions: list[dict[str, str]]
    clarification_answers: dict[str, str]
    clarification_attempts: int

    search_titles: list[str]
    search_plan_rationale: str

    tool_call_count: int
    search_tool_errors: list[str]

    search_retry_count: int
    search_retry_requested: bool
    no_results: bool

    messages: Annotated[list[AnyMessage], add_messages]

    job_data: dict[str, Any]
    analysis: dict[str, Any]

    error: str