"""Scientific data curation workflow orchestration."""

from __future__ import annotations

from scientific_data_curation.agents.answer_evaluator import (
    QUALITY_THRESHOLD,
    evaluate_answer,
)
from scientific_data_curation.agents.answer_generator import generate_answer
from scientific_data_curation.agents.claim_extractor import extract_claims
from scientific_data_curation.agents.claim_validator import validate_claims
from scientific_data_curation.agents.question_evaluator import evaluate_question
from scientific_data_curation.agents.retriever import retrieve_evidence
from scientific_data_curation.schemas import (
    ConfidenceScores,
    EvaluationIssue,
    Evidence,
    ExecutionTrace,
    FinalResult,
    RefinementFeedback,
)


def _has_critical_issues(issues: list[EvaluationIssue]) -> bool:
    return any(issue.severity == "critical" for issue in issues)


def _quality_gate_passed(confidence: ConfidenceScores, issues: list[EvaluationIssue]) -> bool:
    return (
        confidence.claim_support >= QUALITY_THRESHOLD
        and confidence.consistency >= QUALITY_THRESHOLD
        and confidence.evidence_coverage >= QUALITY_THRESHOLD
        and not _has_critical_issues(issues)
    )


def _build_final_result(
    task_id: str,
    terminal_state: str,
    question_evaluation,
    confidence: ConfidenceScores,
    issues: list[EvaluationIssue],
    claim_verifications,
    feedback: RefinementFeedback | None,
    answer: str,
    evidence: list[Evidence],
    trace: ExecutionTrace,
) -> FinalResult:
    return FinalResult(
        task_id=task_id,
        terminal_state=terminal_state,
        question_evaluation=question_evaluation,
        confidence=confidence,
        detected_issues=issues,
        claim_verification=claim_verifications,
        refinement={
            "action": feedback.action if feedback else "none",
            "failure_type": feedback.failure_type if feedback else "none",
            "recommendation": feedback.recommendation if feedback else "",
        },
        execution_trace=trace,
        final_answer=answer,
        evidence=evidence,
    )


def run_workflow(
    task_id: str,
    question: str,
    evidence_corpus: list[Evidence],
    previous_questions: list[dict] | None = None,
    max_iterations: int = 3,
) -> FinalResult:
    """Execute the full scientific curation workflow with bounded refinement."""
    question_eval = evaluate_question(task_id, question, previous_questions)

    if question_eval.duplicate_of or question_eval.question_quality_score < 0.3:
        empty_confidence = ConfidenceScores(
            overall=0.0,
            question_quality=question_eval.question_quality_score,
            evidence_coverage=0.0,
            claim_support=0.0,
            consistency=0.0,
        )
        return _build_final_result(
            task_id=task_id,
            terminal_state="rejected",
            question_evaluation=question_eval,
            confidence=empty_confidence,
            issues=[
                EvaluationIssue(
                    type="question_rejected",
                    severity="critical",
                    description=issue,
                )
                for issue in question_eval.question_issues
            ],
            claim_verifications=[],
            feedback=RefinementFeedback(
                action="none",
                failure_type="invalid_question",
                recommendation="Revise or clarify the question before processing.",
            ),
            answer="",
            evidence=[],
            trace=ExecutionTrace(
                retrieval_count=0,
                claims_extracted=0,
                claims_supported=0,
                claims_unsupported=0,
                critical_issues=len(question_eval.question_issues),
                iterations=0,
            ),
        )

    if question_eval.requires_refinement:
        empty_confidence = ConfidenceScores(
            overall=0.0,
            question_quality=question_eval.question_quality_score,
            evidence_coverage=0.0,
            claim_support=0.0,
            consistency=0.0,
        )
        return _build_final_result(
            task_id=task_id,
            terminal_state="rejected",
            question_evaluation=question_eval,
            confidence=empty_confidence,
            issues=[
                EvaluationIssue(
                    type="ambiguous_question",
                    severity="medium",
                    description=suggestion,
                )
                for suggestion in question_eval.refinement_suggestions
            ],
            claim_verifications=[],
            feedback=RefinementFeedback(
                action="none",
                failure_type="needs_clarification",
                recommendation="; ".join(question_eval.refinement_suggestions),
            ),
            answer="",
            evidence=[],
            trace=ExecutionTrace(
                retrieval_count=0,
                claims_extracted=0,
                claims_supported=0,
                claims_unsupported=0,
                critical_issues=0,
                iterations=0,
            ),
        )

    min_relevance = 0.3
    retrieval_count = 0
    feedback: RefinementFeedback | None = None
    previous_answer: str | None = None
    previous_evidence_hash: str | None = None
    evidence_package = None
    answer = ""
    claims = []
    claim_verifications = []
    issues: list[EvaluationIssue] = []
    confidence = ConfidenceScores(
        overall=0.0,
        question_quality=question_eval.question_quality_score,
        evidence_coverage=0.0,
        claim_support=0.0,
        consistency=0.0,
    )
    iterations = 0

    for iteration in range(1, max_iterations + 1):
        iterations = iteration
        should_retrieve = iteration == 1 or (feedback is not None and feedback.action == "retrieve")

        if should_retrieve:
            if feedback and feedback.action == "retrieve":
                min_relevance = max(0.1, min_relevance - 0.1)
            evidence_package = retrieve_evidence(question, evidence_corpus, min_relevance)
            retrieval_count += 1

            if iteration == 1 and not evidence_package.evidence:
                return _build_final_result(
                    task_id=task_id,
                    terminal_state="insufficient_evidence",
                    question_evaluation=question_eval,
                    confidence=ConfidenceScores(
                        overall=0.0,
                        question_quality=question_eval.question_quality_score,
                        evidence_coverage=0.0,
                        claim_support=0.0,
                        consistency=1.0,
                    ),
                    issues=[
                        EvaluationIssue(
                            type="insufficient_evidence",
                            severity="critical",
                            description="No evidence met the relevance threshold for this question.",
                        )
                    ],
                    claim_verifications=[],
                    feedback=RefinementFeedback(
                        action="retrieve",
                        failure_type="missing_or_weak_evidence",
                        recommendation="Expand evidence corpus or refine the question.",
                    ),
                    answer="",
                    evidence=[],
                    trace=ExecutionTrace(
                        retrieval_count=retrieval_count,
                        claims_extracted=0,
                        claims_supported=0,
                        claims_unsupported=0,
                        critical_issues=1,
                        iterations=iterations,
                    ),
                )

        assert evidence_package is not None
        answer = generate_answer(question, evidence_package, feedback)
        claims = extract_claims(answer, evidence_package.evidence)
        validation = validate_claims(claims)

        claim_verifications, issues, confidence, feedback = evaluate_answer(
            question_eval,
            question,
            answer,
            evidence_package,
            claims,
            previous_answer=previous_answer,
            previous_evidence_hash=previous_evidence_hash,
        )

        for val_issue in validation.issues:
            issues.append(
                EvaluationIssue(
                    type="claim_validation",
                    severity="low",
                    description=val_issue,
                )
            )

        if _quality_gate_passed(confidence, issues):
            supported = sum(1 for v in claim_verifications if v.status == "supported")
            unsupported = sum(
                1 for v in claim_verifications if v.status in ("unsupported", "contradicted")
            )
            return _build_final_result(
                task_id=task_id,
                terminal_state="passed",
                question_evaluation=question_eval,
                confidence=confidence,
                issues=issues,
                claim_verifications=claim_verifications,
                feedback=feedback,
                answer=answer,
                evidence=evidence_package.evidence,
                trace=ExecutionTrace(
                    retrieval_count=retrieval_count,
                    claims_extracted=len(claims),
                    claims_supported=supported,
                    claims_unsupported=unsupported,
                    critical_issues=sum(1 for i in issues if i.severity == "critical"),
                    iterations=iterations,
                ),
            )

        previous_answer = answer
        previous_evidence_hash = evidence_package.evidence_set_hash

        if iteration >= max_iterations:
            break

    supported = sum(1 for v in claim_verifications if v.status == "supported")
    unsupported = sum(
        1 for v in claim_verifications if v.status in ("unsupported", "contradicted")
    )
    return _build_final_result(
        task_id=task_id,
        terminal_state="low_confidence",
        question_evaluation=question_eval,
        confidence=confidence,
        issues=issues,
        claim_verifications=claim_verifications,
        feedback=feedback,
        answer=answer,
        evidence=evidence_package.evidence if evidence_package else [],
        trace=ExecutionTrace(
            retrieval_count=retrieval_count,
            claims_extracted=len(claims),
            claims_supported=supported,
            claims_unsupported=unsupported,
            critical_issues=sum(1 for i in issues if i.severity == "critical"),
            iterations=iterations,
        ),
    )
