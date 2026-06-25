"""Local evidence retrieval using keyword overlap."""

from __future__ import annotations

import hashlib
import re

from scientific_data_curation.schemas import Evidence, EvidencePackage

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "in", "on", "at", "to", "for", "of", "and", "or", "with", "what",
    "how", "does", "do", "did", "this", "that", "based", "from", "by",
}


def _tokenize(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return {t for t in tokens if t not in STOPWORDS and len(t) > 2}


def _relevance_score(question_tokens: set[str], content: str) -> float:
    if not question_tokens:
        return 0.0
    content_tokens = _tokenize(content)
    if not content_tokens:
        return 0.0
    overlap = len(question_tokens & content_tokens)
    return overlap / len(question_tokens)


def compute_evidence_hash(evidence: list[Evidence]) -> str:
    """Deterministic hash from ordered evidence IDs and content."""
    ordered = sorted(evidence, key=lambda e: e.evidence_id)
    payload = "|".join(f"{e.evidence_id}:{e.content}" for e in ordered)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def retrieve_evidence(
    question: str,
    evidence_corpus: list[Evidence],
    min_relevance: float = 0.3,
) -> EvidencePackage:
    """Search local evidence corpus and rank by keyword overlap.

    TODO: Plug in embedding similarity, vector DB, or PubMed retrieval.
    """
    question_tokens = _tokenize(question)
    scored: list[tuple[Evidence, float]] = []

    for item in evidence_corpus:
        score = _relevance_score(question_tokens, item.content)
        if score >= min_relevance:
            scored.append(
                (
                    Evidence(
                        evidence_id=item.evidence_id,
                        source=item.source,
                        content=item.content,
                        relevance_score=round(score, 3),
                    ),
                    score,
                )
            )

    scored.sort(key=lambda pair: pair[1], reverse=True)
    ranked = [ev for ev, _ in scored]
    return EvidencePackage(
        evidence=ranked,
        evidence_set_hash=compute_evidence_hash(ranked),
    )
