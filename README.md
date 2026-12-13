# Talent Market Scout

Talent Market Scout is a Streamlit-based talent-market
research agent.

It searches real job postings through Adzuna and generates
an evidence-based market brief using Gemini.

## Features

- Searches job postings in India and the United States.
- Uses LangGraph StateGraph and typed graph state.
- Uses conditional graph edges.
- Supports human-in-the-loop clarification.
- Uses interrupt() and Command(resume=...).
- Uses MemorySaver as the graph checkpointer.
- Generates job-title variants dynamically using Gemini.
- Uses a LangChain @tool for Adzuna searches.
- Normalizes and deduplicates job postings across title searches.
- Retries transient Adzuna API failures with bounded backoff.
- Retries Gemini calls and can fall back to a separately configured model.
- Checks role relevance against complete title-token matches from the requested role and generated title variants.
- Requests clarification for generic role labels such as Engineer or Analyst.
- Supports up to two no-result search revisions.
- Calculates deterministic salary metrics.
- Extracts skills dynamically from actual job descriptions.
- Counts extracted skills by unique posting.
- Uses Pydantic structured output.
- Supports batched Gemini market analysis.
- Provides Markdown and JSON report downloads.

## Requirements

Python 3.11 or newer is recommended.

## Installation

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows CMD:

```bash
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Environment variables

Copy `.env.example` to `.env`.

Add your credentials:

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

Never commit `.env` to GitHub.

The fallback Gemini model is configurable. If your account does not have access to the example fallback model, set `GEMINI_FALLBACK_MODEL` to a model enabled for your API key.

The Streamlit interface opens in light mode by default and includes a dark-mode switch. Seniority and work-arrangement selections are sent as search terms to Adzuna; they are search hints rather than guaranteed structured filters.

## Run the application

From the project root:

```bash
streamlit run app.py
```

## Run tests

```bash
pytest -q
```

## Architecture

```text
app.py
  |
  v
LangGraph StateGraph
  |
  +--> Request validation
  |
  +--> Clarification
  |      interrupt()
  |      Command(resume=...)
  |
  +--> Gemini search planning
  |
  +--> LangChain search_jobs tool
  |      |
  |      v
  |    Adzuna API
  |
  +--> Normalize and deduplicate
  |
  +--> Dynamic role relevance filtering
  |
  +--> No-result retry
  |
  +--> Deterministic salary analysis
  |
  +--> Dynamic skill extraction
  |      |
  |      v
  |    Count skills by unique posting
  |
  +--> Batched Gemini market analysis
  |
  +--> Pydantic-validated market brief
  |
  v
Streamlit results and downloads
```

## Dynamic skill extraction

Skills are not selected from a predefined list.

Gemini extracts skills from the supplied job titles and
descriptions. Extracted skills are associated with their
posting IDs, normalized, and counted by unique posting.

This allows the analysis to identify skills relevant to
different occupations and industries, including skills
that were not known when the application was written.

Skill extraction is limited by the quality and completeness
of the job descriptions returned by the source.

## Analysis batching

The default batch size is 200.

When more than 200 relevant postings are available, the
analysis is split into batches and consolidated into one
structured market assessment.

Configure the batch size using:

```env
ANALYSIS_BATCH_SIZE=200
```

## Limitations

- Adzuna postings represent a sample of advertised vacancies,
  not the complete hiring market.
- Search-result totals can overlap across title variants.
- Predicted salaries are excluded from disclosed salary
  calculations.
- Missing salary values are not estimated.
- Salary pay periods are not assumed when the source does
  not provide comparable period information.
- Skill extraction depends on the quality and completeness
  of the available job descriptions.
- Role relevance uses generated title variants and a
  title-based matching heuristic.
- Gemini-generated interpretations should be reviewed
  by a human.
- MemorySaver stores graph checkpoints in memory and does
  not preserve them across application restarts.