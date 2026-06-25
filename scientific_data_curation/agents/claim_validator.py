"""Structural validation of extracted claims."""

from __future__ import annotations

import re

from scientific_data_curation.schemas import Claim, ClaimValidationResult

MAX_CLAIM_WORDS = 45
BROAD_PATTERNS = [
    r"\b(all|every|always|never|proves?|guarantees?|universally)\b",
    r"\b(in general|overall|everything)\b",
]


def validate_claims(claims: list[Claim]) -> ClaimValidationResult:
    """Validate claim list for structural quality issues."""
    issues: list[str] = []

    if not claims:
        issues.append("No claims extracted from the answer.")
        return ClaimValidationResult(is_valid=False, issues=issues)

    seen_text: set[str] = set()
    for claim in claims:
        normalized = claim.claim_text.strip().lower()
        if normalized in seen_text:
            issues.append(f"Duplicate claim detected: {claim.claim_id}")
        seen_text.add(normalized)

        word_count = len(claim.claim_text.split())
        if word_count > MAX_CLAIM_WORDS:
            issues.append(f"Claim {claim.claim_id} is too long or compound ({word_count} words).")

        if word_count < 4:
            issues.append(f"Claim {claim.claim_id} is too short to be meaningful.")

        if any(re.search(p, claim.claim_text, re.IGNORECASE) for p in BROAD_PATTERNS):
            issues.append(f"Claim {claim.claim_id} is overly broad or universal.")

        if re.search(r"\band\b.*\band\b", claim.claim_text, re.IGNORECASE):
            issues.append(f"Claim {claim.claim_id} appears to combine multiple assertions.")

    return ClaimValidationResult(is_valid=len(issues) == 0, issues=issues)
