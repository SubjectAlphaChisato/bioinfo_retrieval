"""Tests for claim verification against evidence."""

from scientific_data_curation.evaluators.hallucination import verify_claims_against_evidence
from scientific_data_curation.schemas import Claim, Evidence


def _evidence(evidence_id: str, content: str) -> Evidence:
    return Evidence(evidence_id=evidence_id, source="test", content=content)


def test_supported_claim_detected() -> None:
    evidence = [
        _evidence(
            "ev_001",
            "Drug X showed no statistically significant improvement in overall survival.",
        )
    ]
    claims = [
        Claim(
            claim_id="claim_1",
            claim_text="Drug X showed no statistically significant improvement in overall survival.",
            supporting_evidence_ids=["ev_001"],
        )
    ]
    results = verify_claims_against_evidence(claims, evidence)
    assert results[0].status == "supported"


def test_unsupported_claim_detected() -> None:
    evidence = [_evidence("ev_001", "Drug X was tested in a phase III melanoma trial.")]
    claims = [
        Claim(
            claim_id="claim_2",
            claim_text="Drug X cures metastatic melanoma in all patients.",
            supporting_evidence_ids=["ev_001"],
        )
    ]
    results = verify_claims_against_evidence(claims, evidence)
    assert results[0].status == "unsupported"


def test_contradicted_claim_detected() -> None:
    evidence = [
        _evidence(
            "ev_001",
            "The study found no statistically significant improvement in overall survival for Drug X.",
        )
    ]
    claims = [
        Claim(
            claim_id="claim_3",
            claim_text="Drug X significantly improves overall survival for patients.",
            supporting_evidence_ids=["ev_001"],
        )
    ]
    results = verify_claims_against_evidence(claims, evidence)
    assert results[0].status == "contradicted"
