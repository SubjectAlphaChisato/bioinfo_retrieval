"""Tests for question evaluation heuristics."""

from scientific_data_curation.agents.question_evaluator import evaluate_question


def test_empty_question_rejected() -> None:
    result = evaluate_question("task_empty", "")
    assert result.question_quality_score < 0.3
    assert "empty" in result.question_issues[0].lower()


def test_ambiguous_question_detected() -> None:
    result = evaluate_question("task_ambiguous", "What about cancer drugs?")
    assert result.requires_refinement is True
    assert result.question_quality_score < 0.7
    assert any("vague" in issue.lower() for issue in result.question_issues)


def test_clear_question_passes() -> None:
    question = (
        "What is the effect of Drug X on overall survival in metastatic melanoma "
        "patients based on clinical trial data?"
    )
    result = evaluate_question("task_clear", question)
    assert result.requires_refinement is False
    assert result.question_quality_score >= 0.7
    assert result.duplicate_of is None
