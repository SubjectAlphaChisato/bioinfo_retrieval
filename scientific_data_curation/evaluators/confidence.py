"""Structured confidence score computation."""

from __future__ import annotations

from scientific_data_curation.schemas import (
    Claim,
    ClaimVerification,
    ConfidenceScores,
    EvaluationIssue,
    QuestionEvaluation,
    Evidence,
)

WEIGHTS = {
    "claim_support": 0.40,
    "consistency": 0.30,
    "evidence_coverage": 0.20,
    "question_quality": 0.10,
}


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def calculate_confidence(
    question_evaluation: QuestionEvaluation,
    evidence: list[Evidence],
    claims: list[Claim],
    claim_verifications: list[ClaimVerification],
    issues: list[EvaluationIssue],
) -> ConfidenceScores:
    """Compute weighted confidence scores from evaluation signals."""
    del evidence  # reserved for future evidence-quality features

    total_claims = max(len(claims), 1)
    supported_or_partial = sum(
        1 for v in claim_verifications if v.status in ("supported", "partially_supported")
    )
    evidence_coverage = supported_or_partial / total_claims

    unsupported = sum(1 for v in claim_verifications if v.status == "unsupported")
    contradicted = sum(1 for v in claim_verifications if v.status == "contradicted")
    claim_support = 1.0 - (unsupported + 1.5 * contradicted) / total_claims

    penalty = 0.0
    for issue in issues:
        if issue.severity == "critical":
            penalty += 0.35
        elif issue.severity == "medium":
            penalty += 0.15
        else:
            penalty += 0.05
    consistency = _clamp(1.0 - penalty)

    question_quality = _clamp(question_evaluation.question_quality_score)

    overall = _clamp(
        WEIGHTS["claim_support"] * claim_support
        + WEIGHTS["consistency"] * consistency
        + WEIGHTS["evidence_coverage"] * evidence_coverage
        + WEIGHTS["question_quality"] * question_quality
    )

    return ConfidenceScores(
        overall=round(overall, 3),
        question_quality=round(question_quality, 3),
        evidence_coverage=round(_clamp(evidence_coverage), 3),
        claim_support=round(_clamp(claim_support), 3),
        consistency=round(consistency, 3),
    )
