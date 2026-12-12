
from langgraph.graph import StateGraph, START, END

from talent_scout.state import ScoutState
from talent_scout.tools.jobs_tool import search_jobs
from talent_scout.schemas import JobSearchResult
from talent_scout.analysis.market import analyze_market


def fetch_jobs_node(state: ScoutState) -> dict:
    result = search_jobs.invoke(
        {
            "country": state["country"],
            "role": state["role"],
            "location": state["location"],
            "results_per_page": 50,
        }
    )

    return {"job_data": result}


def analyze_market_node(state: ScoutState) -> dict:
    job_result = JobSearchResult.model_validate(state["job_data"])
    analysis = analyze_market(job_result)

    return {"analysis": analysis.model_dump()}


def build_graph():
    workflow = StateGraph(ScoutState)

    workflow.add_node("fetch_jobs", fetch_jobs_node)
    workflow.add_node("analyze_market", analyze_market_node)

    workflow.add_edge(START, "fetch_jobs")
    workflow.add_edge("fetch_jobs", "analyze_market")
    workflow.add_edge("analyze_market", END)

    return workflow.compile()


scout_graph = build_graph()
