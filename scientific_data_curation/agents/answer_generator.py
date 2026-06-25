"""Template-based answer generation from retrieved evidence."""

from __future__ import annotations

from scientific_data_curation.schemas import EvidencePackage, RefinementFeedback


def _conservative_summary(evidence_contents: list[str]) -> str:
    """Build a cautious answer that mirrors evidence wording."""
    if not evidence_contents:
        return "Insufficient evidence to provide a confident answer."
    parts = [c.rstrip(".") + "." for c in evidence_contents[:3]]
    return (
        "Based on the available evidence, findings are reported cautiously: "
        + " ".join(parts)
        + " Further studies may be needed to confirm these observations."
    )


def generate_answer(
    question: str,
    evidence_package: EvidencePackage,
    feedback: RefinementFeedback | None = None,
) -> str:
    """Generate an evidence-grounded answer using a simple template.

    TODO: Replace with LLM-based synthesis with citation grounding.
    """
    evidence = evidence_package.evidence
    if not evidence:
        return "Insufficient evidence to answer this question."

    contents = [e.content for e in evidence]
    question_lower = question.lower()

    if feedback and feedback.action == "regenerate":
        return _conservative_summary(contents)

    sentences = [e.content.rstrip(".") + "." for e in evidence[:3]]
    answer = "Based on available evidence: " + " ".join(sentences)

    # Extension point: naive overstatement triggers evaluation issues on first pass only.
    if feedback is None:
        if "cause" in question_lower and any("associated" in c.lower() for c in contents):
            answer += " This demonstrates causation."

        if any("no significant" in c.lower() or "not associated" in c.lower() for c in contents):
            if any(w in question_lower for w in ("improve", "effective", "benefit", "does")):
                answer += " Drug X appears to improve overall survival."

        if any("mouse" in c.lower() or "mice" in c.lower() for c in contents):
            if "human" in question_lower:
                answer += " These findings apply directly to all human populations."

    weak_evidence = any(
        phrase in " ".join(contents).lower()
        for phrase in ("may", "suggest", "limited", "preliminary", "small sample")
    )
    if weak_evidence:
        answer += " Evidence is limited; conclusions should be interpreted with caution."

    return answer
