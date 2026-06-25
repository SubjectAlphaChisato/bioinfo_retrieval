# Scientific Data Curation Multi-Agent System

## 1. Overview

This project implements a lightweight multi-agent workflow for scientific data curation.

The system takes scientific questions or tasks as input, validates whether they are answerable, retrieves supporting evidence, generates an evidence-grounded answer, evaluates the answer, and improves it through a bounded refinement loop.

The goal is not to build the most complex agent system. The goal is to build a practical, auditable workflow that can:

* Validate task quality
* Detect ambiguous or weak questions
* Retrieve relevant scientific evidence
* Generate evidence-grounded answers
* Detect hallucinations or unsupported claims
* Improve answer consistency
* Produce structured evaluation metadata
* Maintain evidence traceability
* Provide confidence scores with clear meaning

---

## 2. Why This System Is Needed

Scientific QA and data curation workflows often fail in several ways:

1. **The question is weak or ambiguous**

   Example:

   ```text
   Does this protein improve health?
   ```

   This question is too vague. It does not specify the protein, population, condition, outcome, or evidence type.

2. **The answer contains unsupported claims**

   A model may generate a plausible scientific statement that is not actually supported by the retrieved evidence.

3. **Reasoning is hard to audit**

   A free-form answer does not clearly show which claim came from which evidence.

4. **Confidence scores are opaque**

   A single score such as `0.82` does not explain whether the uncertainty comes from the question, the evidence, the claims, or the reasoning.

5. **Refinement loops can run without meaningful improvement**

   If the system repeatedly regenerates answers without knowing whether the failure came from retrieval or generation, the loop wastes time and tokens.

This design addresses these problems through question validation, claim-level evidence grounding, structured evaluation, and bounded refinement.

---

## 3. High-Level System Architecture

```mermaid
flowchart LR

    A[Input Question / Task]

    A --> B[Question Evaluator]

    B -->|Valid| C[Information Retriever]
    B -->|Needs Clarification| J[Question Refinement]
    B -->|Invalid / Duplicate / Unanswerable| K[Terminal: Rejected]

    J --> B

    C -->|Evidence Found| D[Answer Generator]
    C -->|No Evidence| L[Terminal: Insufficient Evidence]

    D --> M[Claim Extraction]

    M --> N[Claim Validation]

    N --> E[Answer Evaluator]

    E --> E1[Hallucination Detection]
    E --> E2[Internal Consistency Check]
    E --> E3[Evidence Consistency Check]
    E --> E4[Iteration Consistency Check]
    E --> E5[Scientific Reasoning Verification]
    E --> E6[Confidence Scoring]

    E6 --> F{Pass Quality Gate?}

    F -->|Yes| G[Final Output]

    F -->|No and Iteration < 3| H[Refinement Feedback]

    H -->|Need More Evidence| C
    H -->|Regenerate Answer| D

    F -->|No and Iteration = 3| I[Terminal: Low Confidence]
```

---

## 5. Core Design Principles

1. **Validate the question before retrieval**

   Bad questions should not enter the retrieval and generation pipeline.

2. **Ground every major answer claim in evidence**

   The system should not only cite documents; it should map claims to evidence.

3. **Use structured reasoning instead of free-form reasoning**

   The answer is decomposed into atomic claims, and each claim is verified.

4. **Separate failure types**

   The system distinguishes question failure, retrieval failure, generation failure, evidence failure, and consistency failure.

5. **Use bounded self-improvement**

   Refinement is allowed, but the system stops after at most 3 iterations.

6. **Make confidence explainable**

   Confidence is split into question quality, evidence coverage, claim support, and consistency.

7. **Keep the architecture simple**

   The system uses a small number of high-level components and avoids unnecessary multi-agent debate or complex orchestration unless needed later.

---

## 6. Main Components

## 6.1 Question Evaluator

### Purpose

The Question Evaluator checks whether the input task is suitable for processing.

This happens before retrieval.

### Responsibilities

* Detect ambiguous questions
* Detect underspecified questions
* Detect unanswerable questions
* Detect duplicate questions
* Produce question quality metadata

### Example

Bad question:

```text
Does treatment help?
```

Issues:

* Treatment is not specified
* Disease or condition is not specified
* Outcome is not specified
* Population is not specified

Better question:

```text
Does Treatment X improve progression-free survival in patients with Disease Y?
```

### Output Example

```json
{
  "question_quality_score": 0.86,
  "question_issues": [],
  "requires_refinement": false,
  "refinement_suggestions": [],
  "duplicate_of": null
}
```

---

## 6.2 Information Retriever

### Purpose

The Information Retriever gathers evidence relevant to the validated question.

It does not generate the final answer.

### Responsibilities

* Convert the question into retrieval queries
* Retrieve relevant scientific passages or structured data
* Rank evidence by relevance
* Package evidence in a structured format
* Produce an evidence set hash for traceability across iterations

### Output Example

```json
{
  "evidence": [
    {
      "evidence_id": "ev_001",
      "source": "paper_001",
      "content": "The study found no statistically significant survival improvement...",
      "relevance_score": 0.91
    }
  ],
  "evidence_set_hash": "sha256:abc123"
}
```

---

## 6.3 Answer Generator

### Purpose

The Answer Generator creates a candidate answer using only retrieved evidence.

### Responsibilities

* Generate a concise answer
* Avoid unsupported claims
* Mark uncertainty when evidence is weak or mixed
* Use evidence references where appropriate

The generator is not trusted as the final authority. Its output must still pass claim extraction and evaluation.

---

## 6.4 Claim Extraction

### Purpose

Claim Extraction converts the generated answer into atomic, verifiable claims.

This is the foundation of hallucination detection and evidence traceability.

### Example

Answer:

```text
Protein X improves survival and reduces inflammation.
```

Extracted claims:

```json
[
  {
    "claim_id": "claim_001",
    "claim_text": "Protein X improves survival.",
    "source_span": [0, 27],
    "supporting_evidence_ids": ["ev_001"]
  },
  {
    "claim_id": "claim_002",
    "claim_text": "Protein X reduces inflammation.",
    "source_span": [32, 62],
    "supporting_evidence_ids": ["ev_002"]
  }
]
```

---

## 6.5 Claim Validation

### Purpose

Claim Validation checks whether extracted claims are usable for verification.

### Checks

* Empty claim list
* Duplicate claims
* Non-atomic claims
* Claims that are too broad
* Claims that are not scientifically verifiable

This prevents bad claim extraction from corrupting downstream evaluation.

---

## 6.6 Answer Evaluator

### Purpose

The Answer Evaluator verifies the candidate answer.

It does not generate or rewrite the answer. It only evaluates, scores, and provides feedback.

The evaluator includes:

* Hallucination Detection
* Internal Consistency Check
* Evidence Consistency Check
* Iteration Consistency Check
* Scientific Reasoning Verification
* Confidence Scoring

---

## 7. How Evidence Is Made Traceable

## Problem

A common RAG system produces:

```text
Answer -> Citation
```

This is not enough.

A citation attached to an answer does not prove that every claim in the answer is supported.

## Design Decision

This system uses claim-level traceability:

```text
Evidence -> Claim -> Answer
```

Every major claim must include:

```json
{
  "claim_id": "claim_001",
  "claim_text": "Protein X improves survival.",
  "supporting_evidence_ids": ["ev_001"],
  "verification_status": "supported"
}
```

## Why This Helps

Claim-level traceability makes it possible to answer:

1. Which evidence supports this claim?
2. Which claims are unsupported?
3. Which evidence was used in the final answer?
4. Did the model overstate what the evidence says?
5. Did the answer change because evidence changed or because the model became unstable?

## Tradeoff

| Benefit                        | Cost                                           |
| ------------------------------ | ---------------------------------------------- |
| Stronger auditability          | More metadata to store                         |
| Easier hallucination detection | More LLM calls or parsing logic                |
| Better scientific review       | Claim extraction becomes a critical dependency |
| Better confidence scoring      | More complex output schema                     |

---

## 8. How Reasoning Is Made Structured

## Problem

Raw LLM reasoning is difficult to inspect and evaluate.

A free-form answer may sound correct while hiding unsupported claims.

## Design Decision

The system turns answer reasoning into a structured pipeline:

```text
Answer
-> Atomic Claims
-> Claim Validation
-> Evidence Verification
-> Scientific Reasoning Verification
-> Confidence Scoring
```

Instead of asking:

```text
Is this answer good?
```

the system asks:

```text
Which claims does this answer make?
Which evidence supports each claim?
Are any claims contradicted?
Are any scientific reasoning mistakes present?
How consistent is the answer?
```

## Structured Reasoning Metadata

```json
{
  "claim_verification": [
    {
      "claim_id": "claim_001",
      "claim_text": "Protein X improves survival.",
      "status": "contradicted",
      "supporting_evidence_ids": ["ev_001"],
      "rationale": "The evidence reports no statistically significant survival improvement."
    }
  ]
}
```

## Why This Helps

Structured reasoning allows the system to:

* Verify claims individually
* Detect hallucinations more precisely
* Explain why confidence is high or low
* Route failures to retrieval or generation
* Produce machine-readable outputs

---

## 9. Hallucination Detection

## Why Not Only Use an LLM Judge?

A simple evaluator design might use:

```text
Generated Answer -> LLM Judge
```

This is weak because the judge may share the same blind spots as the generator.

## Design Decision

Use evidence-grounded claim verification:

```text
Claim + Evidence -> Grounding Check -> Verification Status
```

Verification statuses:

```text
supported
partially_supported
unsupported
contradicted
```

Hallucination-related issue types:

```text
unsupported_claim
contradicted_by_evidence
hallucinated_citation
speculative_statement
overgeneralization
```

## Example

Claim:

```text
Drug X improves overall survival.
```

Evidence:

```text
The study found no statistically significant improvement in overall survival.
```

Verification result:

```json
{
  "claim_id": "claim_001",
  "status": "contradicted",
  "issue_type": "contradicted_by_evidence",
  "severity": "critical"
}
```

---

## 10. Consistency Evaluation

Consistency is split into three checks.

## 10.1 Internal Consistency

Checks whether the answer contradicts itself.

Example:

```text
Drug X improved survival.
...
No survival improvement was observed.
```

Issue:

```text
internal_inconsistency
```

---

## 10.2 Evidence Consistency

Checks whether the answer aligns with the retrieved evidence.

Example:

```text
Answer: Drug X is effective.
Evidence: Drug X did not show statistically significant benefit.
```

Issue:

```text
evidence_conflict
```

---

## 10.3 Iteration Consistency

Checks whether conclusions change across refinement iterations.

A conclusion changing is not always bad.

The key rule is:

```text
Conclusion changed + evidence unchanged = unstable reasoning
Conclusion changed + evidence changed = justified revision
```

This is why the retriever produces an `evidence_set_hash`.

---

## 11. Scientific Reasoning Verification

## Purpose

Evidence support alone is not sufficient. Scientific reasoning can still be wrong.

Example:

```text
Evidence: Gene X is associated with cancer.
Answer: Gene X causes cancer.
```

The answer overstates association as causation.

## Checks

The Scientific Reasoning Verifier checks for:

* Correlation vs causation errors
* Population mismatch
* Statistical significance misuse
* Overgeneralization
* Unsupported biological mechanism
* Incorrect extrapolation from limited evidence

## Examples

| Evidence              | Bad Answer             | Issue                           |
| --------------------- | ---------------------- | ------------------------------- |
| Mouse model study     | Effective in humans    | Population mismatch             |
| Association observed  | Causes disease         | Correlation-causation error     |
| No significant effect | Treatment is effective | Statistical significance misuse |
| Small cohort          | Universal conclusion   | Overgeneralization              |

---

## 12. Confidence Scoring

## Problem

A single confidence score is hard to interpret.

Example:

```json
{
  "confidence": 0.82
}
```

This does not explain whether uncertainty comes from the question, evidence, claims, or consistency.

## Design Decision

Use multi-dimensional confidence.

```json
{
  "confidence": {
    "overall": 0.81,
    "question_quality": 0.92,
    "evidence_coverage": 0.78,
    "claim_support": 0.84,
    "consistency": 0.79
  }
}
```

## Confidence Dimensions

| Dimension           | Meaning                                                                  |
| ------------------- | ------------------------------------------------------------------------ |
| `question_quality`  | Is the question clear and answerable?                                    |
| `evidence_coverage` | Are the answer claims covered by evidence?                               |
| `claim_support`     | Are claims supported, partially supported, unsupported, or contradicted? |
| `consistency`       | Is the answer internally and externally consistent?                      |
| `overall`           | Weighted aggregate score                                                 |

Default weights:

```text
claim_support      0.40
consistency        0.30
evidence_coverage  0.20
question_quality   0.10
```

## Why Question Quality Has Lower Weight

Question quality is evaluated once before retrieval. It does not change during answer refinement.

The dynamic dimensions — claim support, consistency, and evidence coverage — should dominate the final score because they reflect answer quality.

---

## 13. Quality Gate

The system passes an answer only if:

```text
claim_support >= 0.70
AND
consistency >= 0.70
AND
evidence_coverage >= 0.70
AND
no critical hallucination exists
```

Question quality is not part of the per-iteration gate because it is already enforced before retrieval.

---

## 14. Refinement Loop

## Purpose

The system can improve poor answers, but it must not loop forever.

Maximum refinement iterations:

```text
3
```

## Refinement Routing

The evaluator decides where the workflow should re-enter.

```mermaid
flowchart TD

    A[Evaluation Failure]

    A --> B{Failure Type}

    B -->|Missing Evidence| C[Retrieve More Evidence]
    B -->|Weak Evidence Coverage| C
    B -->|Bad Answer Synthesis| D[Regenerate Answer]
    B -->|Internal Inconsistency| D
    B -->|Scientific Reasoning Error| D

    C --> E[Generate New Answer]
    D --> E

    E --> F[Evaluate Again]
```

## Why This Matters

If the problem is missing evidence, regenerating the answer will not help.

If the problem is bad synthesis, retrieving more evidence may not help.

The refinement router avoids wasting iterations.

---

## 15. Terminal States

The system has four terminal states.

| Terminal State          | Meaning                                          |
| ----------------------- | ------------------------------------------------ |
| `passed`                | Answer passed the quality gate                   |
| `rejected`              | Question was invalid, duplicate, or unanswerable |
| `insufficient_evidence` | Retrieval failed to find usable evidence         |
| `low_confidence`        | Answer failed after 3 refinement attempts        |

This is better than returning a generic failure because downstream systems can route each case differently.

---

## 16. Structured Final Output

Final output should be machine-readable.

```json
{
  "task_id": "task_001",

  "terminal_state": "passed",

  "question_evaluation": {
    "question_quality_score": 0.85,
    "question_issues": [],
    "refinement_suggestions": [],
    "duplicate_of": null
  },

  "confidence": {
    "overall": 0.81,
    "question_quality": 0.92,
    "evidence_coverage": 0.78,
    "claim_support": 0.84,
    "consistency": 0.79
  },

  "detected_issues": [
    {
      "type": "unsupported_claim",
      "severity": "medium",
      "description": "One minor claim was only partially supported."
    }
  ],

  "claim_verification": [
    {
      "claim_id": "claim_001",
      "claim_text": "Protein X improves survival.",
      "status": "supported",
      "supporting_evidence_ids": ["ev_001"]
    }
  ],

  "refinement": {
    "iterations": 2,
    "applied": true,
    "actions": ["retrieve", "regenerate"]
  },

  "execution_trace": {
    "retrieval_count": 12,
    "claims_extracted": 8,
    "claims_supported": 7,
    "claims_unsupported": 1,
    "critical_issues": 0
  },

  "final_answer": "...",

  "evidence": [
    {
      "evidence_id": "ev_001",
      "source": "paper_001",
      "content": "..."
    }
  ]
}
```

---

## 17. Key Tradeoffs

| Design Decision                           | Benefit                                  | Cost                                              |
| ----------------------------------------- | ---------------------------------------- | ------------------------------------------------- |
| Add Question Evaluator                    | Catches bad tasks early                  | Extra evaluation step                             |
| Separate Retriever and Generator          | Cleaner failure isolation                | More orchestration                                |
| Claim Extraction                          | Enables structured reasoning             | Claim extraction quality becomes critical         |
| Claim-Level Evidence Mapping              | Strong traceability                      | More metadata                                     |
| Evidence-Grounded Hallucination Detection | More reliable than judge-only evaluation | More computation                                  |
| Multiple Consistency Checks               | Better diagnosis                         | More evaluator complexity                         |
| Scientific Reasoning Verifier             | Better scientific rigor                  | Domain-specific checks may create false positives |
| Multi-Dimensional Confidence              | More interpretable confidence            | More scoring logic                                |
| Refinement Router                         | Avoids wasted retries                    | Requires clear failure classification             |
| Max 3 Iterations                          | Predictable runtime and cost             | Hard cases may stop early                         |

---

## 18. Why This Design

This design is built around the idea that scientific QA should be auditable.

A normal LLM workflow focuses on generating a good answer.

This workflow focuses on generating an answer that can be checked.

The most important design decisions are:

## 18.1 Question Evaluation Before Retrieval

Bad questions create bad answers. Validating the question first prevents wasted retrieval and generation.

## 18.2 Claim-Level Traceability

Instead of attaching citations to the whole answer, the system maps each claim to supporting evidence.

This makes hallucination detection and scientific review much easier.

## 18.3 Structured Reasoning

The system converts free-form answers into atomic claims, then verifies those claims.

This makes reasoning machine-readable and auditable.

## 18.4 Evidence-Grounded Evaluation

The evaluator does not simply judge answer quality by opinion. It compares claims against retrieved evidence.

## 18.5 Bounded Refinement

The system can improve itself, but only up to 3 iterations. This keeps latency and cost predictable.

## 18.6 Distinct Terminal States

The system separates rejected questions, insufficient evidence, low-confidence answers, and successful answers.

This makes the workflow easier to debug and easier to integrate downstream.

---

## 19. Next Steps

The implementation should focus on the smallest version that demonstrates the full quality-control loop.

## Step 1: Implement Core Schemas and the Minimal Pipeline

Create structured models for:

* `QuestionEvaluation`
* `Evidence`
* `Claim`
* `ClaimValidationResult`
* `ClaimVerification`
* `EvaluationIssue`
* `ConfidenceScores`
* `RefinementFeedback`
* `ExecutionTrace`
* `FinalResult`

Then implement the main pipeline:

```text
Question Evaluator
-> Information Retriever
-> Answer Generator
-> Claim Extractor
-> Claim Validator
-> Answer Evaluator
-> Final Output
```

The first version can use a simple Python loop. LangGraph can be added later if graph orchestration becomes necessary.

---

## Step 2: Implement Evaluation, Quality Gate, and Refinement Routing

Add the evaluator checks:

* Hallucination detection
* Internal consistency
* Evidence consistency
* Iteration consistency
* Scientific reasoning verification
* Multi-dimensional confidence scoring

Then implement the quality gate:

```text
claim_support >= 0.70
AND
consistency >= 0.70
AND
evidence_coverage >= 0.70
AND
no critical hallucination exists
```

Add bounded refinement with a maximum of 3 iterations.

The refinement router should send failures to:

```text
Information Retriever
```

when evidence is missing or weak.

It should send failures to:

```text
Answer Generator
```

when the issue is bad synthesis, inconsistency, or scientific reasoning error.

---

## Step 3: Add Test Cases and an Evaluation Report

Create a small test set covering:

* Good questions
* Ambiguous questions
* Duplicate questions
* Insufficient evidence cases
* Unsupported claims
* Contradicted claims
* Scientific reasoning mistakes

For each test case, report:

* Input question
* Retrieved evidence
* Generated answer
* Extracted claims
* Detected issues
* Confidence scores
* Refinement iterations
* Final terminal state

This will show that the system is not only generating answers, but also validating task quality, detecting unsupported claims, improving consistency, and producing structured evaluation metadata.

---

## 20. Minimal Implementation Plan

A practical file structure could be:

```text
scientific_data_curation/
  README.md
  main.py
  schemas.py
  workflow.py
  agents/
    question_evaluator.py
    retriever.py
    answer_generator.py
    claim_extractor.py
    claim_validator.py
    answer_evaluator.py
  evaluators/
    hallucination.py
    consistency.py
    scientific_reasoning.py
    confidence.py
  data/
    sample_tasks.json
    sample_evidence.json
  tests/
    test_question_evaluator.py
    test_claim_verification.py
    test_workflow.py
```

Keep the first implementation simple.

A custom Python loop is enough. LangGraph can be added later if graph orchestration becomes useful.

---

## 21. Success Criteria

The system is successful if it can:

1. Reject poor-quality questions.
2. Detect ambiguous or weak questions.
3. Retrieve relevant evidence.
4. Abstain when evidence is insufficient.
5. Generate evidence-grounded answers.
6. Extract atomic claims from answers.
7. Map claims to supporting evidence.
8. Detect unsupported or contradicted claims.
9. Detect scientific reasoning issues.
10. Detect internal, evidence, and iteration consistency problems.
11. Produce structured confidence scores.
12. Improve outputs through at most 3 refinement loops.
13. Produce machine-readable final metadata.
14. Preserve evidence traceability from final answer back to source evidence.

---

## 22. Summary

This system is intentionally lightweight but evaluation-focused.

It avoids overengineering by using a small number of core stages:

```text
Question Evaluation
-> Evidence Retrieval
-> Answer Generation
-> Claim Verification
-> Evaluation
-> Bounded Refinement
```

The main value of the design is that it makes scientific answers auditable.

Instead of only asking whether an answer sounds good, the system asks:

```text
Is the question valid?
What evidence was retrieved?
What claims were made?
Which evidence supports each claim?
Are any claims unsupported?
Are there scientific reasoning errors?
How confident should we be, and why?
```

That is the core of a reliable scientific data curation workflow.
