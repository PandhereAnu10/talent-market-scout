import json
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage, RemoveMessage
from langgraph.graph.message import REMOVE_ALL_MESSAGES
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import interrupt

from talent_scout.state import ScoutState
from talent_scout.tools.jobs_tool import search_jobs
from talent_scout.schemas import JobSearchResult, SearchPlan, MarketInsights
from talent_scout.analysis.market import analyze_market
from talent_scout.llm.client import get_gemini_model
from talent_scout.prompts import (
    SEARCH_PLANNING_PROMPT,
    TOOL_CALLING_PROMPT,
    MARKET_ANALYSIS_PROMPT,
)
from talent_scout.schemas import JobSearchResult, SearchPlan, MarketInsights
from talent_scout.config import settings
from talent_scout.schemas import (
    JobSearchResult,
    MarketAnalysis,
    MarketInsights,
    SearchPlan,
)


BROAD_ROLE_NAMES = {
    "engineer", "developer", "analyst", "designer", "manager",
    "consultant", "scientist",
}


def validate_request_node(state: ScoutState) -> dict:
    """Check whether the job market research request is sufficiently clear."""
    questions = []
    role = state.get("role", "").strip()
    location = state.get("location", "").strip()
    country = state.get("country", "").strip().lower()

    if not role:
        questions.append({"field": "role", "question": "Which job role or specialization should I research?"})
    elif role.lower() in BROAD_ROLE_NAMES:
        questions.append({"field": "role", "question": f"What specific {role.lower()} specialization should I focus on?"})
    if not location:
        questions.append({"field": "location", "question": "Which city or region should I focus on?"})
    if country not in {"in", "us"}:
        questions.append({"field": "country", "question": "Should I search in India or the United States?"})
    return {"clarification_needed": bool(questions), "clarification_questions": questions}


def route_request(state: ScoutState) -> str:
    return "clarify_request" if state.get("clarification_needed", False) else "plan_search"


def clarify_request_node(state: ScoutState) -> dict:
    questions = state.get("clarification_questions", [])
    answers = interrupt({"message": "I need a little more information before researching.", "questions": questions})
    updated_values = {}
    for question in questions:
        field = question["field"]
        answer = answers.get(field, "").strip()
        if answer:
            updated_values[field] = answer
    return {
        **updated_values,
        "clarification_answers": answers,
        "clarification_attempts": state.get("clarification_attempts", 0) + 1,
    }


def plan_search_node(state: ScoutState) -> dict:
    """Ask Gemini for relevant title variants before retrieval."""
    model = get_gemini_model().with_structured_output(SearchPlan)
    plan = model.invoke([
        SystemMessage(content=SEARCH_PLANNING_PROMPT),
        HumanMessage(content=(
            f"Role: {state['role']}\nCountry: {state['country']}\n"
            f"Location: {state['location']}\n"
            "Return relevant job-title variants for this search."
        )),
    ])
    titles = []
    seen = set()
    for title in [state["role"], *plan.search_titles]:
        cleaned = title.strip()
        if cleaned and cleaned.casefold() not in seen and len(titles) < 5:
            seen.add(cleaned.casefold())
            titles.append(cleaned)
    return {
        "search_titles": titles,
        "search_plan_rationale": plan.rationale,
        "tool_call_count": 0,
        "messages": [
            RemoveMessage(id=REMOVE_ALL_MESSAGES),
            SystemMessage(content=TOOL_CALLING_PROMPT),
            HumanMessage(content=(
                f"Search titles: {json.dumps(titles)}\n"
                f"Country code: {state['country']}\n"
                f"Location: {state['location']}\n"
                "Use search_jobs for each relevant title."
            )),
        ],
    }


def tool_agent_node(state: ScoutState) -> dict:
    """Let Gemini decide which registered job-search tool calls to make."""
    model = get_gemini_model().bind_tools([search_jobs])
    response = model.invoke(state.get("messages", []))
    return {"messages": [response]}


def route_tool_agent(state: ScoutState) -> str:
    messages = state.get("messages", [])
    last_message = messages[-1] if messages else None
    if isinstance(last_message, AIMessage) and last_message.tool_calls:
        return "execute_tools"
    return "collect_jobs"


def route_after_tool_execution(state: ScoutState) -> str:
    return "collect_jobs" if state.get("tool_call_count", 0) >= 5 else "tool_agent"


def execute_tool_calls_node(state: ScoutState) -> dict:
    """Execute only tool calls explicitly requested by Gemini."""
    messages = state.get("messages", [])
    last_message = messages[-1]
    tool_messages = []
    executed_count = state.get("tool_call_count", 0)
    for call in last_message.tool_calls:
        if executed_count >= 5:
            break
        if call.get("name") != search_jobs.name:
            tool_messages.append(ToolMessage(
                content="Unsupported tool.", tool_call_id=call["id"]
            ))
            continue
        args = dict(call.get("args", {}))
        args["country"] = state["country"]
        args["location"] = state["location"]
        args["results_per_page"] = min(int(args.get("results_per_page", 50)), 50)
        args["role"] = args.get("role") or args.get("what") or state["role"]
        try:
            result = search_jobs.invoke(args)
            content = json.dumps(result, default=str)
        except Exception as exc:
            content = json.dumps({"tool_error": str(exc)})
        tool_messages.append(ToolMessage(content=content, tool_call_id=call["id"]))
        executed_count += 1
    return {"messages": tool_messages, "tool_call_count": executed_count}

def is_relevant_job(role: str, title: str) -> bool:
    """Check whether a job title is relevant to the requested role."""

    role = role.casefold().strip()
    title = title.casefold().strip()

    aliases = {
        "data analyst": [
            "data analyst",
            "business intelligence analyst",
            "bi analyst",
            "reporting analyst",
            "business data analyst",
            "analytics analyst",
        ],
    }

    role_aliases = aliases.get(role, [role])

    return any(alias in title for alias in role_aliases)

def collect_jobs_node(state: ScoutState) -> dict:
    """Combine tool results, deduplicate postings, and identify relevant jobs."""

    combined_jobs = []
    seen = set()
    total_available = 0
    fetched_count = 0
    pages_fetched = 0
    errors = []

    for message in state.get("messages", []):
        if not isinstance(message, ToolMessage):
            continue

        try:
            payload = json.loads(message.content)
        except (TypeError, json.JSONDecodeError):
            continue

        if "tool_error" in payload:
            errors.append(payload["tool_error"])
            continue

        total_available += int(payload.get("total_available", 0) or 0)
        fetched_count += int(payload.get("fetched_count", 0) or 0)
        pages_fetched += int(payload.get("pages_fetched", 0) or 0)

        for job in payload.get("jobs", []):
            key = job.get("job_id") or "|".join([
                str(job.get("title", "")).casefold(),
                str(job.get("company", "")).casefold(),
                str(job.get("location", "")).casefold(),
            ])

            if key not in seen:
                seen.add(key)
                combined_jobs.append(job)

    if not combined_jobs and errors:
        raise RuntimeError(
            "All job-search tool calls failed: " + "; ".join(errors)
        )

    relevant_jobs = [
        job for job in combined_jobs
        if is_relevant_job(state["role"], job.get("title", ""))
    ]

    result = JobSearchResult(
        country=state["country"].upper(),
        query=state["role"],
        location=state["location"],
        total_available=total_available,
        fetched_count=fetched_count,
        unique_count=len(combined_jobs),
        pages_fetched=pages_fetched,
        jobs=combined_jobs,
    )

    job_data = result.model_dump()
    job_data["relevant_jobs"] = relevant_jobs
    job_data["relevant_count"] = len(relevant_jobs)
    job_data["search_result_count"] = total_available

    return {
        "job_data": job_data,
        "search_tool_errors": errors,
    }

def check_search_results_node(state: ScoutState) -> dict:
    job_data = state.get("job_data", {})
    jobs = job_data.get("relevant_jobs", [])
    total_available = job_data.get("total_available", 0)
    if total_available > 0 and jobs:
        return {"search_retry_requested": False, "no_results": False}
    if state.get("search_retry_count", 0) >= 1:
        return {"search_retry_requested": False, "no_results": True}
    answers = interrupt({
        "message": "No matching job postings were found. Please check or revise your search.",
        "questions": [
            {"field": "role", "question": "Would you also like to change the job role? Leave blank to keep the current role."},
            {"field": "location", "question": "No matching postings were found for this location. Please confirm or correct the city or region."},
        ],
    })
    updated_values = {}
    for field in ("role", "location"):
        answer = answers.get(field, "").strip()
        current_value = state.get(field, "")
        if answer and answer.casefold() != current_value.casefold():
            updated_values[field] = answer
    if updated_values:
        return {
            **updated_values,
            "search_retry_requested": True,
            "search_retry_count": state.get("search_retry_count", 0) + 1,
            "no_results": False,
        }
    return {"search_retry_requested": False, "no_results": True}


def route_after_search_check(state: ScoutState) -> str:
    if state.get("search_retry_requested", False):
        return "retry_search"
    if state.get("no_results", False):
        return "no_results"
    return "analyze_market"





def analyze_jobs_in_batches(
    state: ScoutState,
    factual_analysis: MarketAnalysis,
    job_result: JobSearchResult,
) -> MarketInsights:
    """Analyse relevant postings in batches and log progress to terminal."""

    batch_size = settings.ANALYSIS_BATCH_SIZE
    jobs = job_result.jobs

    if batch_size <= 0:
        raise ValueError("ANALYSIS_BATCH_SIZE must be greater than zero.")

    total_batches = (len(jobs) + batch_size - 1) // batch_size

    print(
        f"\n[Batch Analysis] Starting: {len(jobs)} postings | "
        f"Batch size: {batch_size} | Total batches: {total_batches}",
        flush=True,
    )

    model = get_gemini_model().with_structured_output(MarketInsights)
    batch_insights = []

    for start in range(0, len(jobs), batch_size):
        batch_number = len(batch_insights) + 1
        batch = jobs[start:start + batch_size]

        print(
            f"[Batch Analysis] Starting batch {batch_number}/{total_batches} "
            f"({len(batch)} postings)",
            flush=True,
        )

        evidence_jobs = [
            {
                "title": job.title,
                "company": job.company,
                "location": job.location,
                "description": (job.description or "")[:1200],
                "salary_min": job.salary_min,
                "salary_max": job.salary_max,
                "salary_currency": job.salary_currency,
                "salary_is_predicted": job.salary_is_predicted,
                "created_at": job.created_at,
            }
            for job in batch
        ]

        insights = model.invoke([
            SystemMessage(content=MARKET_ANALYSIS_PROMPT),
            HumanMessage(content=json.dumps({
                "role": state["role"],
                "location": state["location"],
                "country": state["country"],
                "batch_number": batch_number,
                "total_batches": total_batches,
                "batch_posting_count": len(batch),
                "deterministic_metrics": factual_analysis.model_dump(),
                "job_posting_evidence": evidence_jobs,
            }, default=str)),
        ])

        batch_insights.append(insights)

        print(
            f"[Batch Analysis] Completed batch {batch_number}/{total_batches}",
            flush=True,
        )

    if len(batch_insights) == 1:
        print(
            "[Batch Analysis] Single batch completed. "
            "No consolidation required.",
            flush=True,
        )
        return batch_insights[0]

    print(
        f"[Batch Analysis] Consolidating {total_batches} batch assessments...",
        flush=True,
    )

    combined_model = get_gemini_model().with_structured_output(
        MarketInsights
    )

    final_insights = combined_model.invoke([
        SystemMessage(
            content=(
                "Combine the following batch-level market assessments "
                "into one overall assessment. Use only the supplied "
                "findings. Do not add unsupported facts. Avoid repeating "
                "the same insight. Preserve uncertainty and limitations."
            )
        ),
        HumanMessage(content=json.dumps({
            "role": state["role"],
            "location": state["location"],
            "country": state["country"],
            "total_relevant_postings": len(jobs),
            "deterministic_metrics": factual_analysis.model_dump(),
            "batch_assessments": [
                item.model_dump() for item in batch_insights
            ],
        }, default=str)),
    ])

    print(
        "[Batch Analysis] Consolidation completed successfully.",
        flush=True,
    )

    return final_insights


def analyze_market_node(state: ScoutState) -> dict:
    """Calculate factual metrics and generate batched AI market insights."""

    job_data = state["job_data"]
    relevant_jobs = job_data.get("relevant_jobs", [])

    job_result = JobSearchResult(
        country=job_data["country"],
        query=job_data["query"],
        location=job_data["location"],
        total_available=len(relevant_jobs),
        fetched_count=len(relevant_jobs),
        unique_count=len(relevant_jobs),
        pages_fetched=job_data["pages_fetched"],
        jobs=relevant_jobs,
    )

    factual_analysis = analyze_market(job_result)
    factual_analysis.search_result_count = job_data.get(
        "search_result_count", 0
    )

    if not relevant_jobs:
        analysis = factual_analysis.model_copy(update={
            "confidence": "low",
            "market_summary": (
                "There is insufficient relevant job-posting evidence "
                "to assess this market."
            ),
            "hiring_outlook": (
                "Unable to determine from the available evidence."
            ),
            "limitations": (
                factual_analysis.limitations
                + ["No relevant job postings were available for analysis."]
            ),
        })
        return {"analysis": analysis.model_dump()}

    insights = analyze_jobs_in_batches(
        state,
        factual_analysis,
        job_result,
    )

    analysis = factual_analysis.model_copy(
        update=insights.model_dump()
    )

    return {"analysis": analysis.model_dump()}


def build_graph():
    workflow = StateGraph(ScoutState)
    workflow.add_node("validate_request", validate_request_node)
    workflow.add_node("clarify_request", clarify_request_node)
    workflow.add_node("plan_search", plan_search_node)
    workflow.add_node("tool_agent", tool_agent_node)
    workflow.add_node("execute_tools", execute_tool_calls_node)
    workflow.add_node("collect_jobs", collect_jobs_node)
    workflow.add_node("check_search_results", check_search_results_node)
    workflow.add_node("analyze_market", analyze_market_node)

    workflow.add_edge(START, "validate_request")
    workflow.add_conditional_edges(
        "validate_request", route_request,
        {"clarify_request": "clarify_request", "plan_search": "plan_search"},
    )
    workflow.add_edge("clarify_request", "validate_request")
    workflow.add_edge("plan_search", "tool_agent")
    workflow.add_conditional_edges(
        "tool_agent", route_tool_agent,
        {"execute_tools": "execute_tools", "collect_jobs": "collect_jobs"},
    )
    workflow.add_conditional_edges(
        "execute_tools", route_after_tool_execution,
        {"tool_agent": "tool_agent", "collect_jobs": "collect_jobs"},
    )
    workflow.add_edge("collect_jobs", "check_search_results")
    workflow.add_conditional_edges(
        "check_search_results", route_after_search_check,
        {"retry_search": "plan_search", "analyze_market": "analyze_market", "no_results": END},
    )
    workflow.add_edge("analyze_market", END)
    return workflow.compile(checkpointer=MemorySaver())


scout_graph = build_graph()
