from talent_scout.analysis.market import (
    aggregate_skills,
)


def test_skills_are_extracted_without_fixed_vocabulary():
    posting_skills = {
        "job-1": [
            "Snowflake",
            "dbt",
            "Data Modeling",
        ],
        "job-2": [
            "Kubernetes",
            "Terraform",
        ],
    }

    result = aggregate_skills(
        posting_skills,
        {"job-1", "job-2"},
    )

    extracted = {
        item["skill"]
        for item in result
    }

    assert "snowflake" in extracted
    assert "dbt" in extracted
    assert "kubernetes" in extracted
    assert "terraform" in extracted


def test_skill_is_counted_once_per_posting():
    posting_skills = {
        "job-1": [
            "Python",
            "python",
            "PYTHON",
        ],
        "job-2": [
            "Python",
        ],
    }

    result = aggregate_skills(
        posting_skills,
        {"job-1", "job-2"},
    )

    python_result = next(
        item
        for item in result
        if item["skill"] == "python"
    )

    assert python_result["count"] == 2


def test_unknown_posting_ids_are_ignored():
    posting_skills = {
        "job-1": ["Python"],
        "unknown-job": ["Unverified Skill"],
    }

    result = aggregate_skills(
        posting_skills,
        {"job-1"},
    )

    extracted = {
        item["skill"]
        for item in result
    }

    assert "python" in extracted
    assert "unverified skill" not in extracted