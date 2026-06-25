"""Internal, evidence, and iteration consistency checks."""

from __future__ import annotations

import re

from scientific_data_curation.schemas import ClaimVerification, EvaluationIssue

CONTRADICTION_PAIRS = [
    (r"\b(increase[sd]?|improve[sd]?|effective)\b", r"\b(decrease[sd]?|worsen|ineffective|no improvement)\b"),
    (r"\b(associated|linked)\b", r"\b(not associated|unrelated)\b"),
    (r"\b(significant)\b", r"\b(no significant|not significant)\b"),
]


def check_internal_consistency(answer: str) -> list[EvaluationIssue]:
    """Detect self-contradictory language within a single answer."""
    issues: list[EvaluationIssue] = []
    sentences = re.split(r"(?<=[.!?])\s+", answer.strip())

    for left, right in CONTRADICTION_PAIRS:
        if re.search(left, answer, re.IGNORECASE) and re.search(right, answer, re.IGNORECASE):
            issues.append(
                EvaluationIssue(
                    type="internal_inconsistency",
                    severity="critical",
                    description="Answer contains contradictory assertions about the same outcome.",
                )
            )
            break

    if len(sentences) >= 2:
        pos_count = len(re.findall(r"\b(improve[sd]?|effective|benefit)\b", answer, re.IGNORECASE))
        neg_count = len(re.findall(r"\b(no significant|not effective|did not improve)\b", answer, re.IGNORECASE))
        if pos_count > 0 and neg_count > 0:
            issues.append(
                EvaluationIssue(
                    type="internal_inconsistency",
                    severity="medium",
                    description="Answer mixes positive and negative efficacy statements.",
                )
            )

    return issues


def check_evidence_consistency(
    claim_verifications: list[ClaimVerification],
) -> list[EvaluationIssue]:
    """Convert contradicted claim verifications into evaluation issues."""
    issues: list[EvaluationIssue] = []
    for verification in claim_verifications:
        if verification.status == "contradicted":
            issues.append(
                EvaluationIssue(
                    type="evidence_inconsistency",
                    severity="critical",
                    description=verification.rationale,
                    claim_id=verification.claim_id,
                )
            )
        elif verification.status == "unsupported":
            issues.append(
                EvaluationIssue(
                    type="unsupported_claim",
                    severity="medium",
                    description=verification.rationale,
                    claim_id=verification.claim_id,
                )
            )
    return issues


def check_iteration_consistency(
    current_answer: str,
    previous_answer: str | None,
    current_evidence_hash: str,
    previous_evidence_hash: str | None,
) -> list[EvaluationIssue]:
    """Flag conclusion shifts when evidence has not changed."""
    if not previous_answer or not previous_evidence_hash:
        return []
    if current_evidence_hash != previous_evidence_hash:
        return []

    def _polarity(text: str) -> str:
        lower = text.lower()
        if re.search(r"\b(no significant|not effective|did not improve)\b", lower):
            return "negative"
        if re.search(r"\b(improve[sd]?|effective|benefit)\b", lower):
            return "positive"
        return "neutral"

    if _polarity(current_answer) != _polarity(previous_answer) and _polarity(previous_answer) != "neutral":
        return [
            EvaluationIssue(
                type="iteration_inconsistency",
                severity="medium",
                description="Answer conclusion changed without a change in retrieved evidence.",
            )
        ]
    return []
