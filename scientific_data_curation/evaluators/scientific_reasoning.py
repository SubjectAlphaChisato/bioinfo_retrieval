"""Scientific reasoning error detection using heuristic rules."""

from __future__ import annotations

import re

from scientific_data_curation.schemas import EvaluationIssue, Evidence

CAUSATION_WORDS = re.compile(r"\b(causes?|proves?|guarantees?|demonstrates causation)\b", re.IGNORECASE)
ASSOCIATION_WORDS = re.compile(r"\b(associated|correlated|linked)\b", re.IGNORECASE)
UNIVERSAL_WORDS = re.compile(r"\b(always|all populations|every patient|universally)\b", re.IGNORECASE)
SIGNIFICANCE_CLAIM = re.compile(r"\b(significant(ly)? effective|proven effective)\b", re.IGNORECASE)


def check_scientific_reasoning(answer: str, evidence: list[Evidence]) -> list[EvaluationIssue]:
    """Detect common scientific reasoning errors in the answer.

    TODO: Replace with domain-specific reasoning models or expert rulesets.
    """
    issues: list[EvaluationIssue] = []
    combined_evidence = " ".join(e.content for e in evidence).lower()
    answer_lower = answer.lower()

    if ASSOCIATION_WORDS.search(combined_evidence) and CAUSATION_WORDS.search(answer_lower):
        issues.append(
            EvaluationIssue(
                type="correlation_causation",
                severity="critical",
                description="Answer implies causation but evidence only reports association.",
            )
        )

    if ("mouse" in combined_evidence or "mice" in combined_evidence) and re.search(
        r"\b(human|patient|clinical)\b", answer_lower
    ):
        if "mouse" not in answer_lower and "mice" not in answer_lower:
            issues.append(
                EvaluationIssue(
                    type="population_mismatch",
                    severity="critical",
                    description="Answer generalizes animal-model findings to humans without qualification.",
                )
            )

    if "no significant" in combined_evidence and SIGNIFICANCE_CLAIM.search(answer_lower):
        issues.append(
            EvaluationIssue(
                type="significance_misuse",
                severity="critical",
                description="Answer claims effectiveness despite evidence reporting no significant effect.",
            )
        )

    if UNIVERSAL_WORDS.search(answer_lower):
        issues.append(
            EvaluationIssue(
                type="overgeneralization",
                severity="medium",
                description="Answer uses universal language not supported by limited evidence.",
            )
        )

    mechanism_claim = re.search(
        r"\b(mechanism|pathway|directly inhibits|directly activates)\b", answer_lower
    )
    mechanism_evidence = re.search(
        r"\b(mechanism|pathway|inhibits|activates)\b", combined_evidence
    )
    if mechanism_claim and not mechanism_evidence:
        issues.append(
            EvaluationIssue(
                type="unsupported_mechanism",
                severity="medium",
                description="Answer asserts a biological mechanism not described in the evidence.",
            )
        )

    return issues
