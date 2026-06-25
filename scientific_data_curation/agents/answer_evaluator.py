"""Orchestrate answer evaluation and refinement routing."""

from __future__ import annotations

from scientific_data_curation.evaluators.confidence import calculate_confidence
from scientific_data_curation.evaluators.consistency import (
    check_evidence_consistency,
    check_internal_consistency,
    check_iteration_consistency,
)
from scientific_data_curation.evaluators.hallucination import verify_claims_against_evidence
from scientific_data_curation.evaluators.scientific_reasoning import check_scientific_reasoning
from scientific_data_curation.schemas import (
    Claim,
    ClaimVerification,
    ConfidenceScores,
    EvaluationIssue,
    EvidencePackage,
    QuestionEvaluation,
    RefinementFeedback,
)

QUALITY_THRESHOLD = 0.70


def _has_critical_issues(issues: list[EvaluationIssue]) -> bool:
    return any(issue.severity == "critical" for issue in issues)


def _quality_gate_passed(confidence: ConfidenceScores, issues: list[EvaluationIssue]) -> bool:
    return (
        confidence.claim_support >= QUALITY_THRESHOLD
        and confidence.consistency >= QUALITY_THRESHOLD
        and confidence.evidence_coverage >= QUALITY_THRESHOLD
        and not _has_critical_issues(issues)
    )


def _build_refinement_feedback(
    confidence: ConfidenceScores,
    issues: list[EvaluationIssue],
    claim_verifications: list[ClaimVerification],
    evidence_count: int,
) -> RefinementFeedback:
    """Determine refinement action based on dominant failure mode."""
    if _quality_gate_passed(confidence, issues):
        return RefinementFeedback(
            action="none",
            failure_type="none",
            recommendation="Answer meets quality thresholds.",
        )

    unsupported = sum(1 for v in claim_verifications if v.status == "unsupported")
    contradicted = sum(1 for v in claim_verifications if v.status == "contradicted")
    reasoning_types = {
        "correlation_causation",
        "population_mismatch",
        "significance_misuse",
        "overgeneralization",
        "unsupported_mechanism",
    }
    has_reasoning_issue = any(i.type in reasoning_types for i in issues)
    has_inconsistency = any(
        i.type in ("internal_inconsistency", "evidence_inconsistency", "iteration_inconsistency")
        for i in issues
    )

    weak_evidence = (
        confidence.evidence_coverage < QUALITY_THRESHOLD
        or evidence_count < 2
        or unsupported >= max(1, len(claim_verifications) // 2)
    )

    if contradicted > 0 or has_inconsistency or has_reasoning_issue:
        failure = "bad_synthesis"
        if contradicted > 0:
            failure = "evidence_contradiction"
        elif has_reasoning_issue:
            failure = "scientific_reasoning_error"
        else:
            failure = "inconsistency"
        return RefinementFeedback(
            action="regenerate",
            failure_type=failure,
            recommendation="Regenerate answer to align with evidence and resolve reasoning issues.",
        )

    if weak_evidence:
        return RefinementFeedback(
            action="retrieve",
            failure_type="missing_or_weak_evidence",
            recommendation="Retrieve additional evidence with broader or lower relevance threshold.",
        )

    return RefinementFeedback(
        action="regenerate",
        failure_type="low_confidence",
        recommendation="Regenerate answer with more conservative synthesis.",
    )


def evaluate_answer(
    question_evaluation: QuestionEvaluation,
    question: str,
    answer: str,
    evidence_package: EvidencePackage,
    claims: list[Claim],
    previous_answer: str | None = None,
    previous_evidence_hash: str | None = None,
) -> tuple[list[ClaimVerification], list[EvaluationIssue], ConfidenceScores, RefinementFeedback]:
    """Run full answer evaluation pipeline and produce refinement feedback."""
    del question  # reserved for future question-answer alignment checks

    evidence = evidence_package.evidence
    claim_verifications = verify_claims_against_evidence(claims, evidence)

    issues: list[EvaluationIssue] = []
    issues.extend(check_internal_consistency(answer))
    issues.extend(check_evidence_consistency(claim_verifications))
    issues.extend(
        check_iteration_consistency(
            answer,
            previous_answer,
            evidence_package.evidence_set_hash,
            previous_evidence_hash,
        )
    )
    issues.extend(check_scientific_reasoning(answer, evidence))

    confidence = calculate_confidence(
        question_evaluation,
        evidence,
        claims,
        claim_verifications,
        issues,
    )

    feedback = _build_refinement_feedback(
        confidence,
        issues,
        claim_verifications,
        len(evidence),
    )

    return claim_verifications, issues, confidence, feedback
