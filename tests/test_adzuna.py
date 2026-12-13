import pytest

from talent_scout.providers.adzuna import AdzunaClient


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, payloads):
        if isinstance(payloads, list):
            self.payloads = list(payloads)
        else:
            self.payloads = [payloads]

        self.calls = []

    def get(self, url, params, timeout):
        self.calls.append((url, params))

        index = min(
            len(self.calls) - 1,
            len(self.payloads) - 1,
        )

        return FakeResponse(self.payloads[index])


def sample_job(job_id="123", salary=80000):
    return {
        "id": job_id,
        "title": "Data Analyst",
        "company": {
            "display_name": "Example Company"
        },
        "location": {
            "display_name": "Bangalore"
        },
        "description": "Python and SQL required.",
        "salary_min": salary,
        "salary_max": 100000,
        "salary_is_predicted": 0,
        "created": "2026-12-10T10:00:00Z",
        "category": {
            "label": "IT Jobs"
        },
        "redirect_url": "https://example.com/job",
    }


def create_client(payload):
    session = FakeSession(payload)

    client = AdzunaClient(
        app_id="test-id",
        app_key="test-key",
        session=session,
    )

    return client, session


def test_search_jobs_normalizes_response():
    client, session = create_client({
        "count": 1,
        "results": [sample_job()],
    })

    result = client.search_jobs(
        country="in",
        what="Data Analyst",
        where="Bangalore",
    )

    assert result.country == "IN"
    assert result.unique_count == 1
    assert result.jobs[0].title == "Data Analyst"
    assert result.jobs[0].salary_currency == "INR"
    assert result.jobs[0].salary_is_predicted is False
    assert len(session.calls) == 1


def test_missing_salary_is_preserved():
    job = sample_job(salary=None)
    job["salary_max"] = None

    client, _ = create_client({
        "count": 1,
        "results": [job],
    })

    result = client.search_jobs(
        country="us",
        what="Data Analyst",
        where="New York",
    )

    assert result.jobs[0].salary_min is None
    assert result.jobs[0].salary_max is None
    assert result.jobs[0].salary_currency == "USD"


def test_duplicate_jobs_are_removed():
    client, _ = create_client({
        "count": 2,
        "results": [
            sample_job("123"),
            sample_job("123"),
        ],
    })

    result = client.search_jobs(
        country="in",
        what="Data Analyst",
        where="Bangalore",
    )

    assert result.fetched_count == 2
    assert result.unique_count == 1


def test_predicted_salary_is_identified():
    job = sample_job()
    job["salary_is_predicted"] = 1

    client, _ = create_client({
        "count": 1,
        "results": [job],
    })

    result = client.search_jobs(
        country="in",
        what="Data Analyst",
        where="Bangalore",
    )

    assert result.jobs[0].salary_is_predicted is True


def test_unsupported_country_is_rejected():
    client, _ = create_client({
        "count": 0,
        "results": [],
    })

    with pytest.raises(ValueError):
        client.search_jobs(
            country="uk",
            what="Data Analyst",
            where="London",
        )


def test_empty_role_is_rejected():
    client, _ = create_client({
        "count": 0,
        "results": [],
    })

    with pytest.raises(ValueError):
        client.search_jobs(
            country="in",
            what=" ",
            where="Bangalore",
        )


def test_pagination_stops_after_requested_pages():
    first_page = {
        "count": 51,
        "results": [
            sample_job(str(i))
            for i in range(50)
        ],
    }

    second_page = {
        "count": 51,
        "results": [
            sample_job("50")
        ],
    }

    client, session = create_client([
        first_page,
        second_page,
    ])

    result = client.search_jobs(
        country="in",
        what="Data Analyst",
        where="Bangalore",
        results_per_page=50,
        max_pages=2,
    )

    assert result.pages_fetched == 2
    assert result.unique_count == 51
    assert len(session.calls) == 2