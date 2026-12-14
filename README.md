# Talent Market Scout

**Talent Market Scout** is a Streamlit-based talent-market research agent that analyzes real job postings and produces evidence-based market briefs for hiring and workforce planning.

It uses **LangGraph** to orchestrate the workflow, **Gemini** for search planning and market analysis, and the **Adzuna API** to retrieve job postings.

**Live application:** https://talent-market-scout-1008.streamlit.app/  
**GitHub repository:** https://github.com/PandhereAnu10/talent-market-scout

## Features

- Searches real job postings in India and the United States.
- Uses LangGraph `StateGraph` with typed graph state.
- Uses conditional edges to control clarification and search workflows.
- Supports human-in-the-loop clarification using `interrupt()` and `Command(resume=...)`.
- Uses `MemorySaver` as the graph checkpointer to support pause-and-resume workflows.
- Generates relevant job-title variants dynamically using Gemini.
- Uses a LangChain `@tool` for Adzuna job searches.
- Normalizes and deduplicates postings across multiple title searches.
- Applies role-relevance checks to reduce unrelated search results.
- Infers seniority from job titles and descriptions and supports seniority filtering.
- Requests clarification for insufficiently specific role descriptions.
- Supports bounded search broadening when too few relevant postings are found.
- Handles API errors and retries transient failures with bounded backoff.
- Supports Gemini retries and a configurable fallback model.
- Calculates salary statistics deterministically using disclosed salary data.
- Excludes predicted and incomplete salary records from salary calculations.
- Extracts skills dynamically from job descriptions rather than relying on a fixed skill list.
- Counts extracted skills by unique job posting.
- Supports batched analysis for large posting collections.
- Uses Pydantic structured output for market analysis.
- Generates market insights, demand signals, compensation analysis, and hiring recommendations.
- Provides downloadable JSON and Markdown market reports.

## Live Demo

Try the deployed application:

**https://talent-market-scout-1008.streamlit.app/**

Enter a job role and location to generate a market brief. If the request needs clarification, the application pauses for user input and resumes the workflow after the answer is submitted.

## Tech Stack

| Component | Technology |
|---|---|
| User interface | Streamlit |
| Workflow orchestration | LangGraph |
| LLM integration | LangChain |
| Language model | Google Gemini |
| Job data | Adzuna API |
| Structured output | Pydantic |
| Data processing | Python |
| Testing | Pytest |

## Architecture

The application follows a state-driven architecture orchestrated by LangGraph.

### System Architecture

![Talent Market Scout Architecture Diagram](src/diagrams/talent_market_scout_architecture_diagram.svg)

### Workflow Diagram

![Talent Market Scout Workflow Diagram](src/diagrams/talent_market_scout_workflow_diagram.svg)

### Workflow Overview

1. **Request validation:** The application validates the requested role, location, country, seniority, and currency.
2. **Clarification:** Ambiguous requests trigger a human-in-the-loop pause. The user's answers are applied to the graph state, and the workflow resumes using the same checkpoint thread.
3. **Search planning:** Gemini generates relevant job-title variations based on the requested role.
4. **Job retrieval:** A LangChain tool calls the Adzuna API to retrieve job postings.
5. **Post-processing:** Results are normalized, deduplicated, and filtered for role relevance and inferred seniority.
6. **Coverage evaluation:** If the number of relevant postings is insufficient, the search can be broadened within the configured retry limit.
7. **Market analysis:** Relevant postings are analyzed in batches. Skills are extracted from job descriptions, while salary statistics are calculated deterministically.
8. **Report generation:** Gemini produces structured market insights, which are rendered into downloadable JSON and Markdown reports.

## Dynamic Skill Extraction

Skills are not selected from a predefined list.

Gemini extracts skills from the available job titles and descriptions. The extracted skills are normalized and associated with their respective posting IDs, allowing the application to count how many unique postings mention each skill.

This makes the analysis adaptable to different occupations and industries, including roles involving technologies that were not explicitly predefined in the application.

Skill extraction depends on the quality and completeness of the job descriptions returned by the data provider.

## Seniority Inference

The Adzuna API does not provide a dedicated, consistently structured seniority field for every posting.

The application therefore infers seniority using job-title and description-based heuristics. This supports filtering for selected seniority levels while retaining an option to analyze all levels.

Because seniority is inferred rather than supplied as a guaranteed structured field, some postings may be classified as unknown or excluded from a specific-level filter.

## Compensation Analysis

Salary metrics are calculated using disclosed salary information from the retrieved postings.

- Predicted salary values are excluded.
- Missing or incomplete salary ranges are excluded from median calculations.
- Invalid salary ranges are excluded.
- Salary currency is selected according to the search country.
- Pay periods are not assumed when the source does not provide comparable information.

The application reports insufficient salary data when there are not enough valid disclosed salary records.

## Analysis Batching

Large collections of relevant job postings are split into batches before market analysis.

The default batch size is configurable through the environment variable:

```env
ANALYSIS_BATCH_SIZE=200
```

This allows the application to process larger posting collections without sending the entire dataset to the language model in one request.

## Installation

Python 3.11 or newer is recommended.

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows CMD:

```cmd
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Environment Variables

Copy `.env.example` to `.env` and add your API credentials.

```env
GEMINI_API_KEY=your_gemini_key
ADZUNA_APP_ID=your_adzuna_app_id
ADZUNA_APP_KEY=your_adzuna_app_key

GEMINI_MODEL=gemini-3.1-flash-lite
GEMINI_FALLBACK_MODEL=gemini-2.5-flash
GEMINI_ATTEMPTS_PER_MODEL=2
GEMINI_RETRY_DELAY_SECONDS=1

ADZUNA_MAX_RETRIES=2
ADZUNA_RETRY_DELAY_SECONDS=1

ANALYSIS_BATCH_SIZE=200
```

These are example values. Use model names enabled for your Gemini API key.

**Never commit your actual `.env` file or API credentials to GitHub.** The repository includes `.env.example` as a configuration template.

For Streamlit Community Cloud, configure credentials and settings through the application's Secrets settings.

## Run the Application

From the project root:

```bash
streamlit run app.py
```

## Run Tests

On Windows CMD:

```cmd
set PYTHONPATH=src
pytest -q
```

## Sample Runs

The repository includes sample outputs for two scenarios:

```text
samples/
├── clear_request/
│   ├── market_brief.json
│   └── market_brief.md
└── ambiguous_request/
    ├── market_brief.json
    └── market_brief.md
```

- **Clear request:** Demonstrates market analysis when the submitted job-search requirements are sufficiently specific.
- **Ambiguous request:** Demonstrates the human-in-the-loop clarification process, including the question asked and the user's answer.

Both scenarios include JSON and Markdown reports.

## Limitations

- Adzuna postings represent a sample of advertised vacancies, not the entire hiring market.
- Search-result counts across title variations may overlap.
- Role relevance is determined using generated title variations and matching heuristics.
- Seniority is inferred from available posting text and may not always be accurate.
- Predicted salaries and incomplete salary records are excluded from disclosed salary calculations.
- Salary pay periods are not assumed when the source does not provide comparable information.
- Skill extraction depends on the quality and completeness of available job descriptions.
- Gemini-generated market interpretations and recommendations should be reviewed by a human.
- `MemorySaver` stores graph checkpoints in memory; checkpoints are not preserved across application restarts.

## Project Structure

```text
talent-market-scout/
├── src/
│   ├── diagrams/
│   │   ├── talent_market_scout_workflow_diagram.png
│   │   └── talent_market_scout_architecture_diagram.png
│   └── talent_scout/
│       ├── analysis/
│       │   └── market.py
│       ├── llm/
│       │   └── client.py
│       ├── providers/
│       │   └── adzuna.py
│       ├── tools/
│       │   └── jobs_tool.py
│       ├── config.py
│       ├── graph.py
│       ├── prompts.py
│       ├── render.py
│       ├── schemas.py
│       └── state.py
├── samples/
│   ├── clear_request/
│   └── ambiguous_request/
├── tests/
├── app.py
├── cli.py
├── requirements.txt
├── .env.example
└── README.md
```

---

**Built with Python, LangGraph, LangChain, Gemini, Streamlit, and Adzuna.**