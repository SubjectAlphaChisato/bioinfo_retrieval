"""Pydantic schemas for the scientific data curation workflow."""

from __future__ import annotations

from pydantic import BaseModel, Field


class QuestionEvaluation(BaseModel):
    question_quality_score: float
    question_issues: list[str]
    requires_refinement: bool
    refinement_suggestions: list[str]
    duplicate_of: str | None = None


class Evidence(BaseModel):
    evidence_id: str
    source: str
    content: str
    relevance_score: float = 1.0


class EvidencePackage(BaseModel):
    evidence: list[Evidence]
    evidence_set_hash: str


class Claim(BaseModel):
    claim_id: str
    claim_text: str
    source_span: tuple[int, int] | None = None
    supporting_evidence_ids: list[str] = Field(default_factory=list)


class ClaimValidationResult(BaseModel):
    is_valid: bool
    issues: list[str]


class ClaimVerification(BaseModel):
    claim_id: str
    claim_text: str
    status: str  # supported | partially_supported | unsupported | contradicted
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    rationale: str


class EvaluationIssue(BaseModel):
    type: str
    severity: str  # low | medium | critical
    description: str
    claim_id: str | None = None


class ConfidenceScores(BaseModel):
    overall: float
    question_quality: float
    evidence_coverage: float
    claim_support: float
    consistency: float


class RefinementFeedback(BaseModel):
    action: str  # retrieve | regenerate | none
    failure_type: str
    recommendation: str


class ExecutionTrace(BaseModel):
    retrieval_count: int
    claims_extracted: int
    claims_supported: int
    claims_unsupported: int
    critical_issues: int
    iterations: int


class FinalResult(BaseModel):
    task_id: str
    terminal_state: str
    question_evaluation: QuestionEvaluation
    confidence: ConfidenceScores
    detected_issues: list[EvaluationIssue]
    claim_verification: list[ClaimVerification]
    refinement: dict
    execution_trace: ExecutionTrace
    final_answer: str
    evidence: list[Evidence]
