import json
import re
import hashlib
from typing import Any

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
    RemoveMessage,
)

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import REMOVE_ALL_MESSAGES
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import interrupt

from talent_scout.state import ScoutState
from talent_scout.tools.jobs_tool import search_jobs
from talent_scout.schemas import (
    JobSearchResult,
    SearchPlan,
    MarketInsights,
    SkillExtraction,
)
from talent_scout.analysis.market import (
    aggregate_skills,
    analyze_market,
)
from talent_scout.llm.client import get_gemini_model
from talent_scout.prompts import (
    SEARCH_PLANNING_PROMPT,
    TOOL_CALLING_PROMPT,
    SKILL_EXTRACTION_PROMPT,
    MARKET_ANALYSIS_PROMPT,
)
from talent_scout.config import settings


MAX_TOOL_CALLS = 5
MAX_SEARCH_RETRIES = 2


def safe_text(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()

    return ""


def make_job_key(job: dict) -> str:
    job_id = safe_text(job.get("job_id"))

    if job_id:
        return job_id

    values = [
        safe_text(job.get("title")).casefold(),
        safe_text(job.get("company")).casefold(),
        safe_text(job.get("location")).casefold(),
        safe_text(job.get("redirect_url")).casefold(),
        safe_text(job.get("description")).casefold(),
    ]
    return "fallback:" + hashlib.sha256("|".join(values).encode("utf-8")).hexdigest()


# ---------------------------------------------------------
# 1. Request validation
# ---------------------------------------------------------

def validate_request_node(state: ScoutState) -> dict:
    questions = []

    role = safe_text(state.get("role"))
    location = safe_text(state.get("location"))
    country = safe_text(state.get("country")).lower()

    if not role:
        questions.append({
            "field": "role",
            "question": "Which job role should I research?",
        })

    generic_role_terms = {
        "engineer", "developer", "analyst", "manager", "designer",
        "consultant", "specialist", "researcher", "architect",
        "scientist", "intern", "executive", "administrator",
    }
    role_tokens = tokenize(role) if role else set()
    if role and role_tokens and role_tokens.issubset(generic_role_terms) and state.get("clarification_attempts", 0) < 2:
        questions.append({
            "field": "role",
            "question": "Could you specify the specialization (for example, Data Analyst, AI Engineer, or Product Designer)?",
        })

    if not location:
        questions.append({
            "field": "location",
            "question": "Which city or region should I focus on?",
        })

    if country not in {"in", "us"}:
        questions.append({
            "field": "country",
            "question": "Should I search in India or the United States?",
        })

    return {
        "clarification_needed": bool(questions),
        "clarification_questions": (
            questions or state.get("clarification_questions", [])
        ),
    }


def route_request(state: ScoutState) -> str:
    if state.get("clarification_needed", False):
        return "clarify_request"

    return "plan_search"


# ---------------------------------------------------------
# 2. Human-in-the-loop clarification
# ---------------------------------------------------------

def clarify_request_node(state: ScoutState) -> dict:
    questions = state.get("clarification_questions", [])

    answers = interrupt({
        "message": "I need a little more information before researching.",
        "questions": questions,
    })

    if not isinstance(answers, dict):
        answers = {}

    updated = {}

    for question in questions:
        field = question.get("field")
        answer = safe_text(answers.get(field))

        if not answer:
            continue

        if field == "country":
            normalized = answer.casefold()

            if normalized in {"india", "in"}:
                answer = "in"

            elif normalized in {
                "united states",
                "united states of america",
                "usa",
                "us",
            }:
                answer = "us"

        updated[field] = answer

    return {
        **updated,
        "clarification_answers": {
            key: safe_text(value)
            for key, value in answers.items()
            if isinstance(value, str)
        },
        "clarification_attempts": (
            state.get("clarification_attempts", 0) + 1
        ),
    }


# ---------------------------------------------------------
# 3. Gemini search planning
# ---------------------------------------------------------

def plan_search_node(state: ScoutState) -> dict:
    role = safe_text(state.get("role"))

    model = get_gemini_model().with_structured_output(
        SearchPlan
    )

    try:
        plan = model.invoke([
            SystemMessage(content=SEARCH_PLANNING_PROMPT),
            HumanMessage(
                content=(
                    f"Role: {role}\n"
                    f"Country: {state['country']}\n"
                    f"Location: {state['location']}\n"
                    "Return relevant job-title variants."
                )
            ),
        ])

        proposed_titles = plan.search_titles
        rationale = plan.rationale

    except Exception:
        proposed_titles = []
        rationale = (
            "Gemini search planning was unavailable. "
            "The exact requested role will be searched."
        )

    titles = []
    seen = set()

    for title in [role, *proposed_titles]:
        cleaned = safe_text(title)

        if not cleaned:
            continue

        key = cleaned.casefold()

        if key not in seen and len(titles) < 5:
            seen.add(key)
            titles.append(cleaned)

    if not titles:
        raise ValueError(
            "A non-empty role is required to plan a search."
        )

    return {
        "search_titles": titles,
        "search_plan_rationale": rationale,
        "tool_call_count": 0,
        "search_tool_errors": [],
        "messages": [
            RemoveMessage(id=REMOVE_ALL_MESSAGES),
            SystemMessage(content=TOOL_CALLING_PROMPT),
            HumanMessage(
                content=(
                    f"Search titles: {json.dumps(titles)}\n"
                    f"Country code: {state['country']}\n"
                    f"Location: {state['location']}\n"
                    "Use search_jobs for these approved titles."
                )
            ),
        ],
    }


# ---------------------------------------------------------
# 4. LangChain tool agent
# ---------------------------------------------------------

def tool_agent_node(state: ScoutState) -> dict:
    model = get_gemini_model().bind_tools([search_jobs])

    response = model.invoke(
        state.get("messages", [])
    )

    return {
        "messages": [response]
    }


def route_tool_agent(state: ScoutState) -> str:
    messages = state.get("messages", [])

    if not messages:
        return "collect_jobs"

    last_message = messages[-1]

    if (
        isinstance(last_message, AIMessage)
        and last_message.tool_calls
    ):
        return "execute_tools"

    return "collect_jobs"


# ---------------------------------------------------------
# 5. Execute tool calls
# ---------------------------------------------------------

def route_after_tool_execution(state: ScoutState) -> str:
    if state.get("tool_call_count", 0) >= MAX_TOOL_CALLS:
        return "collect_jobs"

    return "tool_agent"


def execute_tool_calls_node(state: ScoutState) -> dict:
    messages = state.get("messages", [])

    if not messages:
        return {
            "search_tool_errors": ["No tool-call message was received."]
        }

    last_message = messages[-1]

    tool_messages = []
    errors = list(state.get("search_tool_errors", []))
    executed = state.get("tool_call_count", 0)

    allowed_titles = {
        title.casefold()
        for title in state.get("search_titles", [])
    }

    for call in last_message.tool_calls:
        call_id = call.get("id")

        if executed >= MAX_TOOL_CALLS:
            tool_messages.append(
                ToolMessage(
                    content=json.dumps({
                        "tool_error": "Tool-call limit reached."
                    }),
                    tool_call_id=call_id,
                )
            )
            continue

        if call.get("name") != search_jobs.name:
            error = "Unsupported tool requested."
            errors.append(error)

            tool_messages.append(
                ToolMessage(
                    content=json.dumps({"tool_error": error}),
                    tool_call_id=call_id,
                )
            )
            executed += 1
            continue

        args = dict(call.get("args") or {})

        requested_title = safe_text(
            args.get("role") or args.get("what")
        )

        if requested_title.casefold() not in allowed_titles:
            error = (
                "Search title was not in the approved title list."
            )
            errors.append(error)

            tool_messages.append(
                ToolMessage(
                    content=json.dumps({"tool_error": error}),
                    tool_call_id=call_id,
                )
            )
            executed += 1
            continue

        try:
            try:
                per_page = int(
                    args.get("results_per_page", 50)
                )
            except (TypeError, ValueError):
                per_page = 50

            tool_args = {
                "country": state["country"],
                "location": state["location"],
                "role": requested_title,
                "results_per_page": max(1, min(per_page, 50)),
                "seniority": state.get("seniority", "All levels"),
                "work_arrangement": state.get("work_arrangement", "Any"),
            }

            result = search_jobs.invoke(tool_args)

            content = json.dumps(result, default=str)

        except Exception as exc:
            error = str(exc)
            errors.append(error)

            content = json.dumps({
                "tool_error": error
            })

        tool_messages.append(
            ToolMessage(
                content=content,
                tool_call_id=call_id,
            )
        )

        executed += 1

    return {
        "messages": tool_messages,
        "tool_call_count": executed,
        "search_tool_errors": errors,
    }


# ---------------------------------------------------------
# 6. Dynamic role relevance
# ---------------------------------------------------------

def tokenize(value: str) -> set[str]:
    return set(
        re.findall(
            r"[a-z0-9+#.]+",
            value.casefold(),
        )
    )


def infer_seniority(job: dict) -> str:
    """Infer seniority conservatively from a posting's title/description.

    Adzuna has no dedicated seniority field in this integration. Explicit
    seniority wording in the title takes priority; otherwise use clear
    experience requirements from the description. Ambiguous postings remain
    Unknown so a specific-level filter does not silently treat them as a match.
    """
    title = safe_text(job.get("title")).casefold()
    description = safe_text(job.get("description")).casefold()

    if re.search(r"\b(director|vice president|\bvp\b|head of|chief)\b", title):
        return "Director"
    if re.search(r"\b(lead|tech lead|team lead|principal|staff engineer)\b", title):
        return "Lead"
    if re.search(r"\b(senior|sr\.?)\b", title):
        return "Senior"
    if re.search(
        r"\b(intern|internship|junior|jr\.?|entry[- ]level|graduate|fresher|trainee)\b",
        title,
    ):
        return "Entry level"
    if re.search(r"\b(mid[- ]level|intermediate)\b", title):
        return "Mid level"

    exp_range = re.search(
        r"\b(\d+)\s*(?:-|to)\s*(\d+)\s*(?:years?|yrs?)"
        r"(?:\s+of)?(?:\s+relevant)?\s+experience\b",
        description,
    )
    if exp_range:
        low, high = int(exp_range.group(1)), int(exp_range.group(2))
        if high <= 2:
            return "Entry level"
        if low >= 8:
            return "Lead"
        if low >= 5:
            return "Senior"
        if high <= 5:
            return "Mid level"
        return "Unknown"

    exp_plus = re.search(
        r"\b(\d+)\s*\+\s*(?:years?|yrs?)(?:\s+of)?"
        r"(?:\s+relevant)?\s+experience\b",
        description,
    )
    if exp_plus:
        years = int(exp_plus.group(1))
        if years <= 2:
            return "Entry level"
        if years <= 4:
            return "Mid level"
        if years <= 7:
            return "Senior"
        return "Lead"

    exp_exact = re.search(
        r"\b(\d+)\s*(?:years?|yrs?)(?:\s+of)?"
        r"(?:\s+relevant)?\s+experience\b",
        description,
    )
    if exp_exact:
        years = int(exp_exact.group(1))
        if years <= 2:
            return "Entry level"
        if years <= 5:
            return "Mid level"
        if years <= 9:
            return "Senior"
        return "Lead"

    return "Unknown"


def filter_jobs_by_seniority(
    jobs: list[dict],
    selected: str,
) -> tuple[list[dict], int]:
    """Apply inferred seniority; keep unclassified counts separately."""
    for job in jobs:
        job["inferred_seniority"] = infer_seniority(job)

    unknown_count = sum(
        job["inferred_seniority"] == "Unknown"
        for job in jobs
    )

    if not selected or selected == "All levels":
        return jobs, unknown_count

    # For a specific level, only confidently classified matches are included.
    filtered = [
        job for job in jobs
        if job["inferred_seniority"] == selected
    ]
    return filtered, unknown_count


def is_relevant_job(
    role: str,
    title: str,
    search_titles: list[str] | None = None,
) -> bool:
    """
    Match a posting against the requested role and
    Gemini-generated title variants.

    No occupation-specific alias dictionary is used.
    """
    candidate = safe_text(title).casefold()

    if not candidate:
        return False

    requested_titles = search_titles or [role]
    title_tokens = tokenize(candidate)

    for phrase in requested_titles:
        phrase_tokens = tokenize(safe_text(phrase))
        if phrase_tokens and phrase_tokens.issubset(title_tokens):
            return True

    return False


# ---------------------------------------------------------
# 7. Collect and deduplicate results
# ---------------------------------------------------------

def collect_jobs_node(state: ScoutState) -> dict:
    combined = []
    seen = set()

    total_available = 0
    fetched_count = 0
    pages_fetched = 0
    errors = []
    
    tool_messages = [
        message
        for message in state.get("messages", [])
        if isinstance(message, ToolMessage)
    ]

    # Fallback: if Gemini did not call the search tool,
    # execute the approved searches directly.
    if not tool_messages:
        print("No tool call received. Running fallback Adzuna search.")

        for title in state.get("search_titles", []):
            try:
                result = search_jobs.invoke({
                    "country": state["country"],
                    "location": state["location"],
                    "role": title,
                    "results_per_page": 50,
                    "seniority": state.get("seniority", "All levels"),
                    "work_arrangement": state.get("work_arrangement", "Any"),
                })

                tool_messages.append(
                    ToolMessage(
                        content=json.dumps(result, default=str),
                        tool_call_id=f"fallback_{len(tool_messages)}",
                    )
                )

            except Exception as exc:
                errors.append(f"{title}: {exc}")

    for message in tool_messages:
        if not isinstance(message, ToolMessage):
            continue

        try:
            payload = json.loads(message.content)
        except (TypeError, json.JSONDecodeError):
            errors.append("A tool returned invalid JSON.")
            continue

        if not isinstance(payload, dict):
            errors.append("A tool returned an unexpected result.")
            continue

        if "tool_error" in payload:
            errors.append(str(payload["tool_error"]))
            continue

        try:
            total_available += int(
                payload.get("total_available", 0) or 0
            )
            fetched_count += int(
                payload.get("fetched_count", 0) or 0
            )
            pages_fetched += int(
                payload.get("pages_fetched", 0) or 0
            )
        except (TypeError, ValueError):
            errors.append("A tool returned invalid count fields.")
            continue

        for job in payload.get("jobs", []):
            if not isinstance(job, dict):
                continue

            key = make_job_key(job)

            if key not in seen:
                seen.add(key)
                combined.append(job)

    if not combined and errors:
        raise RuntimeError(
            "Job searches failed: " + "; ".join(errors)
        )
        
    print("Total combined postings:", len(combined))
    print("Search tool errors:", errors)

    relevant = [
        job
        for job in combined
        if is_relevant_job(
            state["role"],
            job.get("title", ""),
            state.get("search_titles", []),
        )
    ]

    role_relevant_count = len(relevant)
    selected_seniority = state.get("seniority", "All levels")
    relevant, seniority_unknown_count = filter_jobs_by_seniority(
        relevant,
        selected_seniority,
    )
    print(
        f"Role-relevant postings: {role_relevant_count}; "
        f"seniority-filtered postings: {len(relevant)}; "
        f"unclassified seniority: {seniority_unknown_count}"
    )

    result = JobSearchResult(
        country=state["country"].upper(),
        query=state["role"],
        location=state["location"],
        total_available=total_available,
        fetched_count=fetched_count,
        unique_count=len(combined),
        pages_fetched=pages_fetched,
        jobs=combined,
    )

    job_data = result.model_dump()
    job_data["relevant_jobs"] = relevant
    job_data["relevant_count"] = len(relevant)
    job_data["role_relevant_count"] = role_relevant_count
    job_data["search_result_count"] = total_available
    job_data["seniority_filter"] = selected_seniority
    job_data["seniority_unclassified_count"] = seniority_unknown_count
    if selected_seniority and selected_seniority != "All levels":
        job_data["seniority_note"] = (
            "Seniority is inferred from job titles and explicit experience "
            "requirements; Adzuna does not provide a dedicated seniority field. "
            f"{seniority_unknown_count} postings with unknown seniority were "
            "excluded from this specific-level result."
        )

    return {
        "job_data": job_data,
        "search_tool_errors": errors,
    }


# ---------------------------------------------------------
# 8. No-result handling and bounded retries
# ---------------------------------------------------------

def check_search_results_node(state: ScoutState) -> dict:
    job_data = state.get("job_data", {})
    relevant = job_data.get("relevant_jobs", [])

    if relevant:
        return {
            "search_retry_requested": False,
            "no_results": False,
        }

    retry_count = state.get("search_retry_count", 0)

    if retry_count >= MAX_SEARCH_RETRIES:
        return {
            "search_retry_requested": False,
            "no_results": True,
        }

    answers = interrupt({
        "message": (
            "No relevant postings were found. "
            "You can revise the role or location."
        ),
        "questions": [
            {
                "field": "role",
                "question": (
                    "Would you like to revise the job role? "
                    "Leave blank to keep it."
                ),
            },
            {
                "field": "location",
                "question": (
                    "Would you like to revise the location? "
                    "Leave blank to keep it."
                ),
            },
        ],
    })

    if not isinstance(answers, dict):
        answers = {}

    updated = {}

    for field in ("role", "location"):
        answer = safe_text(answers.get(field))
        current = safe_text(state.get(field))

        if answer and answer.casefold() != current.casefold():
            updated[field] = answer

    if not updated:
        return {
            "search_retry_requested": False,
            "no_results": True,
        }

    return {
        **updated,
        "search_retry_requested": True,
        "search_retry_count": retry_count + 1,
        "no_results": False,
    }


def route_after_search_check(state: ScoutState) -> str:
    if state.get("search_retry_requested", False):
        return "retry_search"

    if state.get("no_results", False):
        return "no_results"

    return "analyze_market"


# ---------------------------------------------------------
# 9. Dynamic skill extraction
# ---------------------------------------------------------

def extract_skills_for_batch(
    batch: list,
) -> dict[str, list[str]]:
    """
    Extract skills from the actual descriptions in a batch.

    Gemini returns skills grouped by posting ID. The
    deterministic aggregation step counts each skill once
    per posting.
    """
    model = get_gemini_model().with_structured_output(
        SkillExtraction
    )

    evidence = [
        {
            "posting_id": job.job_id,
            "title": job.title,
            "description": (job.description or "")[:5000],
        }
        for job in batch
    ]

    extracted = model.invoke([
        SystemMessage(content=SKILL_EXTRACTION_PROMPT),
        HumanMessage(
            content=json.dumps({
                "job_postings": evidence,
            })
        ),
    ])

    valid_ids = {
        job.job_id
        for job in batch
    }

    result = {}

    for item in extracted.posting_skills:
        posting_id = item.posting_id

        if posting_id not in valid_ids:
            continue

        skills = [
            skill.strip()
            for skill in item.skills
            if isinstance(skill, str) and skill.strip()
        ]

        result[posting_id] = skills

    return result


# ---------------------------------------------------------
# 10. Batched Gemini market analysis
# ---------------------------------------------------------

def analyze_jobs_in_batches(
    state: ScoutState,
    factual_analysis,
    job_result: JobSearchResult,
):
    settings.validate_batch_size()

    batch_size = settings.ANALYSIS_BATCH_SIZE
    jobs = job_result.jobs

    total_batches = (
        len(jobs) + batch_size - 1
    ) // batch_size

    model = get_gemini_model().with_structured_output(
        MarketInsights
    )

    batch_insights = []
    posting_skills = {}
    skill_extraction_errors = []
    
    total_jobs = len(jobs)

    total_batches = (
        total_jobs + batch_size - 1
    ) // batch_size

    print("\n========== MARKET ANALYSIS BATCHING ==========")
    print(f"Relevant postings: {total_jobs}")
    print(f"Configured batch size: {batch_size}")
    print(f"Total batches: {total_batches}")

    selected_seniority = state.get("seniority", "All levels") or "All levels"
    seniority_instruction = (
        f"\nThe requested seniority filter is: {selected_seniority}. "
        "The postings supplied have already been filtered for this selection. "
        "Describe the market for this selected seniority only. Do not label the "
        "sample as mid-level, senior, director, or another level unless that "
        "matches the selected filter and the supplied evidence. If the sample "
        "is small, state that limitation instead of generalizing."
        if selected_seniority != "All levels"
        else "\nThe request covers all seniority levels. Do not imply that the "
             "sample represents only one seniority level."
    )
    analysis_system_prompt = MARKET_ANALYSIS_PROMPT + seniority_instruction

    for start in range(0, len(jobs), batch_size):
        batch_number = start // batch_size + 1
        batch = jobs[start:start + batch_size]

        print(
            f"Analysing batch {batch_number}/{total_batches} "
            f"({len(batch)} postings)"
        )

        evidence = [
            {
                "job_id": job.job_id,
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

        insight = model.invoke([
            SystemMessage(content=analysis_system_prompt),
            HumanMessage(
                content=json.dumps({
                    "role": state["role"],
                    "location": state["location"],
                    "country": state["country"],
                    "requested_seniority": selected_seniority,
                    "batch_number": batch_number,
                    "total_batches": total_batches,
                    "batch_posting_count": len(batch),
                    "deterministic_metrics": (
                        factual_analysis.model_dump()
                    ),
                    "job_posting_evidence": evidence,
                }, default=str)
            ),
        ])

        batch_insights.append(insight)

        try:
            extracted = extract_skills_for_batch(batch)
            posting_skills.update(extracted)

        except Exception as exc:
            skill_extraction_errors.append(
                f"Batch {batch_number}: {exc}"
            )

    valid_posting_ids = {
        job.job_id
        for job in jobs
    }

    top_skills = aggregate_skills(
        posting_skills,
        valid_posting_ids,
    )

    if len(batch_insights) == 1:
        combined_insights = batch_insights[0]

    else:
        consolidation_model = (
            get_gemini_model()
            .with_structured_output(MarketInsights)
        )

        combined_insights = consolidation_model.invoke([
            SystemMessage(
                content=(
                    "Combine these batch assessments into one "
                    "overall market assessment. Use only the "
                    "supplied findings. Avoid repetition and "
                    "preserve uncertainty and limitations. "
                    + seniority_instruction
                )
            ),
            HumanMessage(
                content=json.dumps({
                    "role": state["role"],
                    "location": state["location"],
                    "country": state["country"],
                    "requested_seniority": selected_seniority,
                    "total_relevant_postings": len(jobs),
                    "deterministic_metrics": (
                        factual_analysis.model_dump()
                    ),
                    "batch_assessments": [
                        item.model_dump()
                        for item in batch_insights
                    ],
                }, default=str)
            ),
        ])

    return combined_insights, top_skills, skill_extraction_errors


# ---------------------------------------------------------
# 11. Final market analysis
# ---------------------------------------------------------

def analyze_market_node(state: ScoutState) -> dict:
    job_data = state["job_data"]
    relevant = job_data.get("relevant_jobs", [])

    result = JobSearchResult(
        country=job_data["country"],
        query=job_data["query"],
        location=job_data["location"],
        total_available=len(relevant),
        fetched_count=len(relevant),
        unique_count=len(relevant),
        pages_fetched=job_data["pages_fetched"],
        jobs=relevant,
    )

    factual = analyze_market(result)

    factual.search_result_count = (
        job_data.get("search_result_count", 0)
    )

    if not relevant:
        analysis = factual.model_copy(
            update={
                "confidence": "low",
                "market_summary": (
                    "There is insufficient relevant job-posting "
                    "evidence to assess this market."
                ),
                "hiring_outlook": (
                    "Unable to determine from the available evidence."
                ),
                "limitations": [
                    "No relevant job postings were available for analysis."
                ],
            }
        )

        return {
            "analysis": analysis.model_dump()
        }

    insights, top_skills, skill_errors = analyze_jobs_in_batches(
        state,
        factual,
        result,
    )

    limitations = list(insights.limitations)

    seniority_note = job_data.get("seniority_note")
    if seniority_note:
        limitations.append(seniority_note)

    if skill_errors:
        limitations.append(
            "Dynamic skill extraction was incomplete: "
            + "; ".join(skill_errors)
        )

    final_analysis = factual.model_copy(
        update={
            **insights.model_dump(),
            "top_skills": top_skills,
            "limitations": limitations,
        }
    )

    return {
        "analysis": final_analysis.model_dump()
    }


# ---------------------------------------------------------
# 12. Build LangGraph
# ---------------------------------------------------------

def build_graph():
    workflow = StateGraph(ScoutState)

    workflow.add_node(
        "validate_request",
        validate_request_node,
    )
    workflow.add_node(
        "clarify_request",
        clarify_request_node,
    )
    workflow.add_node(
        "plan_search",
        plan_search_node,
    )
    workflow.add_node(
        "tool_agent",
        tool_agent_node,
    )
    workflow.add_node(
        "execute_tools",
        execute_tool_calls_node,
    )
    workflow.add_node(
        "collect_jobs",
        collect_jobs_node,
    )
    workflow.add_node(
        "check_search_results",
        check_search_results_node,
    )
    workflow.add_node(
        "analyze_market",
        analyze_market_node,
    )

    workflow.add_edge(START, "validate_request")

    workflow.add_conditional_edges(
        "validate_request",
        route_request,
        {
            "clarify_request": "clarify_request",
            "plan_search": "plan_search",
        },
    )

    workflow.add_edge(
        "clarify_request",
        "validate_request",
    )

    workflow.add_edge(
        "plan_search",
        "tool_agent",
    )

    workflow.add_conditional_edges(
        "tool_agent",
        route_tool_agent,
        {
            "execute_tools": "execute_tools",
            "collect_jobs": "collect_jobs",
        },
    )

    workflow.add_conditional_edges(
        "execute_tools",
        route_after_tool_execution,
        {
            "tool_agent": "tool_agent",
            "collect_jobs": "collect_jobs",
        },
    )

    workflow.add_edge(
        "collect_jobs",
        "check_search_results",
    )

    workflow.add_conditional_edges(
        "check_search_results",
        route_after_search_check,
        {
            "retry_search": "plan_search",
            "analyze_market": "analyze_market",
            "no_results": END,
        },
    )

    workflow.add_edge(
        "analyze_market",
        END,
    )

    return workflow.compile(
        checkpointer=MemorySaver()
    )


scout_graph = build_graph()