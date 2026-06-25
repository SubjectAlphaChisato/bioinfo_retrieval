# Scientific Data Curation Multi-Agent Workflow

A lightweight, modular Python workflow for validating scientific questions, retrieving local evidence, generating evidence-grounded answers, extracting and verifying atomic claims, and producing structured confidence-scored output with bounded refinement.

## Overview

This system implements a deterministic, testable scientific data curation pipeline without external APIs. It uses Pydantic schemas, heuristic evaluators, and a simple Python orchestration loop to:

- Validate scientific question quality
- Detect ambiguous or weak questions
- Retrieve supporting evidence from a local corpus
- Generate evidence-grounded answers
- Extract and validate atomic claims
- Detect unsupported or contradicted claims
- Check answer consistency and scientific reasoning
- Compute structured confidence scores
- Refine failed answers up to 3 iterations
- Emit machine-readable `FinalResult` JSON

## Why This System Is Needed

Scientific Q&A pipelines often fail silently: vague questions produce confident-sounding but ungrounded answers, claims drift from source evidence, and reasoning errors (correlation treated as causation, animal data generalized to humans) go unchecked. This workflow makes each step explicit, traceable, and measurable so downstream consumers can trust—or appropriately discount—the final output.

## High-Level Architecture

```mermaid
flowchart LR
    A[Input Question] --> B[Question Evaluator]
    B -->|Valid| C[Information Retriever]
    B -->|Needs Clarification / Invalid| K[Rejected]
    C -->|Evidence Found| D[Answer Generator]
    C -->|No Evidence| L[Insufficient Evidence]
    D --> M[Claim Extractor]
    M --> N[Claim Validator]
    N --> E[Answer Evaluator]
    E --> E1[Hallucination Detection]
    E --> E2[Internal Consistency]
    E --> E3[Evidence Consistency]
    E --> E4[Iteration Consistency]
    E --> E5[Scientific Reasoning]
    E --> E6[Confidence Scoring]
    E --> G{Quality Gate}
    G -->|Pass| H[Final Output - passed]
    G -->|Fail & iter < 3| I{Refinement Router}
    I -->|retrieve| C
    I -->|regenerate| D
    G -->|Fail & iter = 3| J[Final Output - low_confidence]
```

## Sequence Diagram

```mermaid
sequenceDiagram
    participant User
    participant Workflow
    participant QEval as Question Evaluator
    participant Retriever
    participant AGen as Answer Generator
    participant Claims as Claim Extractor/Validator
    participant AEval as Answer Evaluator
    participant Gate as Quality Gate

    User->>Workflow: task_id, question, evidence_corpus
    Workflow->>QEval: evaluate_question()
    alt rejected or ambiguous
        QEval-->>Workflow: QuestionEvaluation
        Workflow-->>User: FinalResult (rejected)
    else valid question
        Workflow->>Retriever: retrieve_evidence()
        alt no evidence
            Workflow-->>User: FinalResult (insufficient_evidence)
        else evidence found
            loop up to 3 iterations
                Workflow->>AGen: generate_answer()
                Workflow->>Claims: extract_claims(), validate_claims()
                Workflow->>AEval: evaluate_answer()
                AEval-->>Workflow: verifications, issues, confidence, feedback
                Workflow->>Gate: check thresholds
                alt passed
                    Workflow-->>User: FinalResult (passed)
                else failed
                    Workflow->>Workflow: route retrieve or regenerate
                end
            end
            Workflow-->>User: FinalResult (low_confidence)
        end
    end
```

## Main Components

| Module | Role |
|--------|------|
| `agents/question_evaluator.py` | Heuristic question quality, ambiguity, duplicate detection |
| `agents/retriever.py` | Keyword-overlap evidence search with deterministic hash |
| `agents/answer_generator.py` | Template-based synthesis (LLM extension point) |
| `agents/claim_extractor.py` | Sentence-level atomic claim extraction |
| `agents/claim_validator.py` | Structural claim validation |
| `agents/answer_evaluator.py` | Orchestrates evaluators and refinement routing |
| `evaluators/hallucination.py` | Claim–evidence verification |
| `evaluators/consistency.py` | Internal, evidence, and iteration consistency |
| `evaluators/scientific_reasoning.py` | Correlation/causation, population, significance checks |
| `evaluators/confidence.py` | Weighted confidence aggregation |
| `workflow.py` | End-to-end orchestration and quality gate |
| `schemas.py` | Pydantic models for all structured I/O |

## How Evidence Is Traceable

- Each retrieved `Evidence` object carries `evidence_id`, `source`, `content`, and `relevance_score`.
- `EvidencePackage.evidence_set_hash` is a deterministic SHA-256 digest of ordered evidence IDs and content.
- Claims map to `supporting_evidence_ids`; `ClaimVerification` records status and rationale per claim.
- `FinalResult` includes the full evidence list used in the final iteration.

## How Reasoning Is Structured

1. **Question gate** — invalid or ambiguous questions never reach retrieval.
2. **Claim decomposition** — answers are split into atomic, verifiable claims.
3. **Multi-evaluator pipeline** — hallucination, consistency, and scientific reasoning run independently.
4. **Confidence aggregation** — weighted scores quantify overall trust.
5. **Bounded refinement** — failures route to retrieve or regenerate, max 3 iterations.

## Hallucination Detection Approach

`verify_claims_against_evidence` compares each claim to mapped (or all) evidence using:

- Lexical token overlap for support strength
- Negation-aware positive-assertion detection
- Contradiction phrase matching (`no significant`, `not associated`, etc.)
- Status labels: `supported`, `partially_supported`, `unsupported`, `contradicted`

**TODO:** Replace with NLI models or LLM entailment checks.

## Consistency Evaluation

- **Internal** — conflicting efficacy language within one answer
- **Evidence** — contradicted/unsupported claims become `EvaluationIssue` entries
- **Iteration** — conclusion polarity shifts without evidence hash change

## Scientific Reasoning Verification

Heuristic rules flag:

- Correlation vs. causation overstatement
- Animal-model to human generalization
- Significance misuse (`no significant` evidence vs. effective claims)
- Universal language (`always`, `all populations`)
- Unsupported biological mechanisms

## Confidence Scoring

Default weights:

```python
WEIGHTS = {
    "claim_support": 0.40,
    "consistency": 0.30,
    "evidence_coverage": 0.20,
    "question_quality": 0.10,
}
```

All scores are clamped to `[0.0, 1.0]`.

## Quality Gate

```python
THRESHOLD = 0.70

passed = (
    confidence.claim_support >= THRESHOLD
    and confidence.consistency >= THRESHOLD
    and confidence.evidence_coverage >= THRESHOLD
    and no critical issue exists
)
```

## Refinement Loop

On quality gate failure (and `iteration < 3`):

| Failure mode | Action |
|--------------|--------|
| Missing or weak evidence | `retrieve` (lowers relevance threshold) |
| Bad synthesis, inconsistency, reasoning errors | `regenerate` (conservative answer template) |

## Terminal States

| State | Meaning |
|-------|---------|
| `passed` | Quality gate met |
| `rejected` | Invalid, duplicate, or ambiguous question |
| `insufficient_evidence` | No evidence above relevance threshold |
| `low_confidence` | Failed quality gate after max iterations |

## Structured Final Output Example

```json
{
  "task_id": "task_001",
  "terminal_state": "passed",
  "question_evaluation": {
    "question_quality_score": 0.95,
    "question_issues": [],
    "requires_refinement": false,
    "refinement_suggestions": [],
    "duplicate_of": null
  },
  "confidence": {
    "overall": 0.995,
    "question_quality": 0.95,
    "evidence_coverage": 1.0,
    "claim_support": 1.0,
    "consistency": 1.0
  },
  "detected_issues": [],
  "claim_verification": [
    {
      "claim_id": "claim_de3695bd",
      "claim_text": "Secondary analysis suggested a trend toward improved progression-free survival...",
      "status": "supported",
      "supporting_evidence_ids": ["ev_005", "ev_001"],
      "rationale": "Claim terms strongly overlap with evidence content."
    }
  ],
  "refinement": {
    "action": "none",
    "failure_type": "none",
    "recommendation": "Answer meets quality thresholds."
  },
  "execution_trace": {
    "retrieval_count": 1,
    "claims_extracted": 1,
    "claims_supported": 1,
    "claims_unsupported": 0,
    "critical_issues": 0,
    "iterations": 1
  },
  "final_answer": "Based on available evidence: ...",
  "evidence": [
    {
      "evidence_id": "ev_001",
      "source": "mock_paper_001",
      "content": "The phase III trial found no statistically significant improvement...",
      "relevance_score": 0.857
    }
  ]
}
```

## Tradeoffs

| Choice | Benefit | Cost |
|--------|---------|------|
| Heuristics over LLMs | Deterministic, fast, testable | Lower nuance on complex claims |
| Local evidence corpus | No API dependencies | Limited recall vs. live literature search |
| Sentence-level claims | Simple, inspectable | May miss compound or implicit claims |
| Template answer generator | Predictable demo behavior | Not production-grade synthesis |
| Simple Python loop | Easy to debug and extend | No distributed orchestration |

## Why This Design

- **Modularity** — each agent/evaluator is independently testable.
- **Structured I/O** — Pydantic schemas enable JSON pipelines and auditing.
- **Explicit quality gate** — pass/fail is measurable, not subjective.
- **Bounded refinement** — prevents infinite retry loops.
- **Extension points** — TODO comments mark where LLMs, embeddings, and PubMed fit.

## Three Next Steps

1. **Plug in an LLM** for `generate_answer` with citation-grounded prompting.
2. **Add embedding retrieval** (vector DB or local sentence-transformers) in `retriever.py`.
3. **Replace lexical hallucination checks** with NLI or entailment models.

## Minimal Implementation Plan

1. Define Pydantic schemas (`schemas.py`)
2. Implement agents with heuristics and TODO extension points
3. Implement evaluators (hallucination, consistency, reasoning, confidence)
4. Wire `workflow.py` with quality gate and refinement routing
5. Add sample data, tests, and `main.py` demo runner

## Success Criteria

- [x] `python main.py` runs successfully
- [x] `pytest` passes
- [x] Workflow returns structured `FinalResult` objects
- [x] At least one sample task passes
- [x] At least one ambiguous task is rejected
- [x] At least one insufficient-evidence task returns `insufficient_evidence`
- [x] At least one task produces detected evaluation issues
- [x] README contains architecture and sequence diagrams
- [x] Refinement loop stops after at most 3 iterations
- [x] Final outputs include evidence, claims, confidence, issues, and execution trace

## Quick Start

```bash
# From repository root
python scientific_data_curation/main.py

# Run tests
pytest scientific_data_curation/tests -v
```

## Project Layout

```text
scientific_data_curation/
  README.md
  main.py
  schemas.py
  workflow.py
  agents/
  evaluators/
  data/
  tests/
```
