"""CLI demo runner for the scientific data curation workflow."""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Allow running as `python main.py` from within the package directory.
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scientific_data_curation.schemas import Evidence
from scientific_data_curation.workflow import run_workflow


def _load_json(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def main() -> None:
    """Load sample tasks and evidence, run workflow, print JSON results."""
    data_dir = Path(__file__).resolve().parent / "data"
    tasks = _load_json(data_dir / "sample_tasks.json")
    evidence_raw = _load_json(data_dir / "sample_evidence.json")
    evidence_corpus = [Evidence(**item) for item in evidence_raw]

    previous_questions: list[dict] = []
    results = []

    for task in tasks:
        result = run_workflow(
            task_id=task["task_id"],
            question=task["question"],
            evidence_corpus=evidence_corpus,
            previous_questions=previous_questions,
        )
        previous_questions.append(task)
        results.append(result.model_dump())

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
