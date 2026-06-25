"""Integration tests for the scientific curation workflow."""

import json
from pathlib import Path

from scientific_data_curation.schemas import Evidence
from scientific_data_curation.workflow import run_workflow

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _load_evidence() -> list[Evidence]:
    raw = json.loads((DATA_DIR / "sample_evidence.json").read_text(encoding="utf-8"))
    return [Evidence(**item) for item in raw]


def test_good_task_returns_passed() -> None:
    question = (
        "What is the effect of Drug X on overall survival in metastatic melanoma "
        "patients based on clinical trial data?"
    )
    result = run_workflow(
        task_id="test_pass",
        question=question,
        evidence_corpus=_load_evidence(),
    )
    assert result.terminal_state == "passed"
    assert result.confidence.overall >= 0.7
    assert len(result.evidence) > 0


def test_ambiguous_task_returns_rejected() -> None:
    result = run_workflow(
        task_id="test_reject",
        question="What about cancer drugs?",
        evidence_corpus=_load_evidence(),
    )
    assert result.terminal_state == "rejected"
    assert result.question_evaluation.requires_refinement is True


def test_no_evidence_task_returns_insufficient_evidence() -> None:
    result = run_workflow(
        task_id="test_no_evidence",
        question="What is the role of protein ZYX-999 in cellular respiration in E. coli?",
        evidence_corpus=_load_evidence(),
    )
    assert result.terminal_state == "insufficient_evidence"


def test_bad_answer_produces_issues_or_low_confidence() -> None:
    result = run_workflow(
        task_id="test_bad_answer",
        question="Does Drug X improve overall survival in metastatic melanoma patients?",
        evidence_corpus=_load_evidence(),
        max_iterations=1,
    )
    assert result.terminal_state in ("low_confidence", "passed")
    assert len(result.detected_issues) > 0 or result.terminal_state == "low_confidence"
    assert result.execution_trace.iterations <= 3
