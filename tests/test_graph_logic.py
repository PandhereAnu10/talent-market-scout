from talent_scout.graph import (
    is_relevant_job,
    validate_request_node,
)


def test_role_relevance_uses_generated_variants():
    variants = [
        "Customer Success Manager",
        "Client Success Manager",
    ]

    assert is_relevant_job(
        "Customer Success Manager",
        "Customer Success Manager",
        variants,
    )

    assert is_relevant_job(
        "Customer Success Manager",
        "Client Success Manager",
        variants,
    )

    assert not is_relevant_job(
        "Customer Success Manager",
        "Senior Python Developer",
        variants,
    )


def test_role_relevance_is_not_tied_to_one_occupation():
    assert is_relevant_job(
        "Data Analyst",
        "Data Analyst",
        ["Data Analyst"],
    )

    assert is_relevant_job(
        "Product Designer",
        "Product Designer",
        ["Product Designer"],
    )

    assert is_relevant_job(
        "DevOps Engineer",
        "DevOps Engineer",
        ["DevOps Engineer"],
    )


def test_validation_handles_missing_values():
    result = validate_request_node({
        "role": None,
        "location": None,
        "country": None,
    })

    assert result["clarification_needed"] is True
    assert len(result["clarification_questions"]) == 3


def test_specific_role_does_not_trigger_unnecessary_clarification():
    result = validate_request_node({
        "role": "Machine Learning Engineer",
        "location": "Mumbai",
        "country": "in",
    })

    assert result["clarification_needed"] is False
    assert result["clarification_questions"] == []