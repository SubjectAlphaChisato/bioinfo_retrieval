"""Hallucination detection via lexical and negation heuristics."""

from __future__ import annotations

import re

from scientific_data_curation.schemas import Claim, ClaimVerification, Evidence

CONTRADICTION_PHRASES = [
    "no significant",
    "not statistically significant",
    "no statistically significant",
    "not associated",
    "did not improve",
    "failed to",
    "no evidence",
    "not effective",
    "no improvement",
    "did not reduce",
]

POSITIVE_ASSERTION_PATTERNS = [
    r"\b(improves?|improved|effective|benefit|reduces?|increases?|causes?|demonstrates?|cures?)\b",
    r"\b(significantly improves?|proven effective)\b",
]

NEGATION_PREFIX = re.compile(
    r"\b(no|not|never|without|lack of|did not|does not|failed to)\b",
    re.IGNORECASE,
)

NEGATION_PATTERN = re.compile(r"\b(no|not|never|without|lack)\b", re.IGNORECASE)


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _evidence_text(claim: Claim, evidence: list[Evidence]) -> str:
    id_map = {e.evidence_id: e.content for e in evidence}
    if claim.supporting_evidence_ids:
        return " ".join(id_map.get(eid, "") for eid in claim.supporting_evidence_ids)
    return " ".join(e.content for e in evidence)


def _has_positive_assertion(text: str) -> bool:
    for pattern in POSITIVE_ASSERTION_PATTERNS:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            window_start = max(0, match.start() - 30)
            window = text[window_start : match.start()]
            if NEGATION_PREFIX.search(window):
                continue
            return True
    return False


def _has_contradiction_phrase(text: str) -> bool:
    lower = text.lower()
    return any(phrase in lower for phrase in CONTRADICTION_PHRASES)


def verify_claims_against_evidence(
    claims: list[Claim],
    evidence: list[Evidence],
) -> list[ClaimVerification]:
    """Verify each claim against supporting evidence using heuristics.

    TODO: Replace with NLI model or LLM-based entailment checking.
    """
    results: list[ClaimVerification] = []

    for claim in claims:
        ev_text = _evidence_text(claim, evidence)
        claim_lower = claim.claim_text.lower()
        ev_lower = ev_text.lower()

        claim_tokens = _tokenize(claim.claim_text)
        ev_tokens = _tokenize(ev_text)
        overlap_ratio = len(claim_tokens & ev_tokens) / max(len(claim_tokens), 1)

        supporting_ids = claim.supporting_evidence_ids or [e.evidence_id for e in evidence]

        if not ev_text.strip():
            results.append(
                ClaimVerification(
                    claim_id=claim.claim_id,
                    claim_text=claim.claim_text,
                    status="unsupported",
                    supporting_evidence_ids=[],
                    rationale="No supporting evidence available for this claim.",
                )
            )
            continue

        ev_negated = _has_contradiction_phrase(ev_lower)
        claim_positive = _has_positive_assertion(claim_lower)
        claim_negated = _has_contradiction_phrase(claim_lower) or bool(NEGATION_PATTERN.search(claim_lower))

        if ev_negated and claim_positive and not claim_negated:
            status = "contradicted"
            rationale = "Claim asserts a positive effect but evidence reports no significant benefit or association."
        elif claim_negated and not ev_negated and _has_positive_assertion(ev_lower):
            status = "contradicted"
            rationale = "Claim negates an outcome that evidence supports."
        elif claim_positive and not _has_positive_assertion(ev_text) and overlap_ratio < 0.6:
            status = "unsupported"
            rationale = "Claim asserts outcomes not stated in the evidence."
        elif overlap_ratio >= 0.5:
            status = "supported"
            rationale = "Claim terms strongly overlap with evidence content."
        elif overlap_ratio >= 0.35:
            status = "partially_supported"
            rationale = "Claim partially overlaps with evidence; some details may be inferred."
        else:
            status = "unsupported"
            rationale = "Claim lacks sufficient lexical support in retrieved evidence."

        results.append(
            ClaimVerification(
                claim_id=claim.claim_id,
                claim_text=claim.claim_text,
                status=status,
                supporting_evidence_ids=supporting_ids,
                rationale=rationale,
            )
        )

    return results
