"""Question quality evaluation using lightweight heuristics."""

from __future__ import annotations

import re

from scientific_data_curation.schemas import QuestionEvaluation

VAGUE_PATTERNS = [
    r"^what about\b",
    r"^tell me\b",
    r"^something about\b",
    r"^is it good\b",
    r"^how does it work\b",
    r"^anything on\b",
    r"^info on\b",
]

SCIENTIFIC_ENTITY_PATTERNS = [
    r"\b(gene|protein|drug|mutation|pathway|enzyme|receptor|antibody|virus|bacteria)\b",
    r"\b[A-Z]{2,10}\d*\b",
    r"\b[A-Z][a-z]+(?:-[A-Z0-9]+)+\b",
]

OUTCOME_PATTERNS = [
    r"\b(survival|efficacy|mortality|risk|outcome|effect|association|response|expression)\b",
    r"\b(improve|reduce|increase|decrease|inhibit|activate)\w*\b",
]

POPULATION_PATTERNS = [
    r"\b(patient|human|mouse|mice|rat|cohort|population|cell line|in vitro|clinical)\w*\b",
    r"\b(e\.?\s*coli|bacteri\w*|yeast|organism)\b",
]

MIN_QUALITY_SCORE = 0.3


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _has_pattern(text: str, patterns: list[str]) -> bool:
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)


def evaluate_question(
    task_id: str,
    question: str,
    previous_questions: list[dict] | None = None,
) -> QuestionEvaluation:
    """Evaluate scientific question quality using rule-based heuristics.

    TODO: Replace heuristics with LLM-based evaluation or embedding similarity.
    """
    del task_id  # reserved for logging / tracing in future implementations

    issues: list[str] = []
    suggestions: list[str] = []
    duplicate_of: str | None = None

    stripped = question.strip()

    if not stripped:
        issues.append("Question is empty.")
        return QuestionEvaluation(
            question_quality_score=0.0,
            question_issues=issues,
            requires_refinement=False,
            refinement_suggestions=["Provide a non-empty scientific question."],
            duplicate_of=None,
        )

    if len(stripped) < 10:
        issues.append("Question is too short or malformed.")
        suggestions.append("Expand the question with specific scientific context.")

    normalized = _normalize(stripped)

    if previous_questions:
        for prev in previous_questions:
            prev_q = prev.get("question", "")
            if _normalize(prev_q) == normalized:
                duplicate_of = prev.get("task_id") or prev_q
                issues.append(f"Duplicate of previous question: {duplicate_of}")
                break

    if _has_pattern(normalized, VAGUE_PATTERNS):
        issues.append("Question is vague and lacks specificity.")
        suggestions.append("Specify the entity, population, and outcome of interest.")

    has_entity = _has_pattern(stripped, SCIENTIFIC_ENTITY_PATTERNS)
    has_outcome = _has_pattern(stripped, OUTCOME_PATTERNS)
    has_population = _has_pattern(stripped, POPULATION_PATTERNS)

    if not has_entity:
        issues.append("Missing identifiable scientific entity (gene, drug, protein, etc.).")
        suggestions.append("Name the biological or clinical entity under study.")

    if not has_outcome and "?" in stripped:
        issues.append("Missing clear outcome or effect of interest.")
        suggestions.append("State the outcome you want to evaluate (e.g., survival, risk, efficacy).")

    if not has_population and has_entity and has_outcome:
        issues.append("Missing population or experimental context.")
        suggestions.append("Specify the population or model system (e.g., patients, mice, cell lines).")

    requires_refinement = (
        duplicate_of is None
        and (
            _has_pattern(normalized, VAGUE_PATTERNS)
            or (not has_entity and not has_outcome)
            or (has_entity and not has_outcome and not has_population)
        )
    )

    if duplicate_of:
        score = 0.1
    elif not issues:
        score = 0.95
    elif requires_refinement:
        score = 0.45
    elif len(issues) == 1:
        score = 0.55
    else:
        score = max(MIN_QUALITY_SCORE, 0.7 - 0.15 * len(issues))

    if not suggestions and requires_refinement:
        suggestions.append("Clarify the scientific entity, population, and measurable outcome.")

    return QuestionEvaluation(
        question_quality_score=round(score, 3),
        question_issues=issues,
        requires_refinement=requires_refinement,
        refinement_suggestions=suggestions,
        duplicate_of=duplicate_of,
    )
