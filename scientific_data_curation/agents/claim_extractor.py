"""Extract atomic claims from generated answers."""

from __future__ import annotations

import hashlib
import re

from scientific_data_curation.schemas import Claim, Evidence

FILLER_PATTERNS = [
    r"^based on (the )?available evidence[,:]?\s*",
    r"^further studies may be needed.*$",
    r"^evidence is limited.*$",
    r"^insufficient evidence.*$",
]

SCIENTIFIC_HINTS = re.compile(
    r"\b(study|trial|patient|significant|associated|mutation|drug|protein|gene|"
    r"survival|risk|cohort|mouse|human|effective|improve|reduce|cause|demonstrates)\b",
    re.IGNORECASE,
)


def _claim_id(text: str) -> str:
    digest = hashlib.md5(text.strip().lower().encode()).hexdigest()[:8]
    return f"claim_{digest}"


def _is_filler(sentence: str) -> bool:
    stripped = sentence.strip()
    if len(stripped) < 15:
        return True
    for pattern in FILLER_PATTERNS:
        if re.match(pattern, stripped, re.IGNORECASE):
            return True
    return not SCIENTIFIC_HINTS.search(stripped)


def _map_evidence(sentence: str, evidence: list[Evidence]) -> list[str]:
    """Map claim to evidence IDs via token overlap."""
    claim_tokens = set(re.findall(r"[a-z0-9]+", sentence.lower()))
    mapped: list[tuple[str, float]] = []
    for ev in evidence:
        ev_tokens = set(re.findall(r"[a-z0-9]+", ev.content.lower()))
        if not ev_tokens:
            continue
        overlap = len(claim_tokens & ev_tokens) / max(len(claim_tokens), 1)
        if overlap >= 0.2:
            mapped.append((ev.evidence_id, overlap))
    mapped.sort(key=lambda x: x[1], reverse=True)
    return [ev_id for ev_id, _ in mapped[:3]]


def extract_claims(answer: str, evidence: list[Evidence]) -> list[Claim]:
    """Split answer into atomic claims and map supporting evidence.

    TODO: Use LLM-based claim decomposition for finer granularity.
    """
    raw_sentences = re.split(r"(?<=[.!?])\s+", answer.strip())
    claims: list[Claim] = []
    cursor = 0

    for sentence in raw_sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        start = answer.find(sentence, cursor)
        end = start + len(sentence) if start >= 0 else None
        span = (start, end) if start >= 0 and end is not None else None
        if start >= 0:
            cursor = end or cursor

        if _is_filler(sentence):
            continue

        claim_text = sentence
        claims.append(
            Claim(
                claim_id=_claim_id(claim_text),
                claim_text=claim_text,
                source_span=span,
                supporting_evidence_ids=_map_evidence(claim_text, evidence),
            )
        )

    return claims
