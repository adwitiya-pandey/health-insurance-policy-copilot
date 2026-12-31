from __future__ import annotations

import json
from pathlib import Path

from clause_assist.contracts import (
    Answer,
    ChunkRecord,
    CorpusDocument,
    EvaluationCase,
    EvidenceReference,
    GeneratorDraft,
    SessionState,
)

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"
CONTRACTS = {
    "answer": Answer,
    "chunk_record": ChunkRecord,
    "corpus_document": CorpusDocument,
    "evaluation_case": EvaluationCase,
    "evidence_reference": EvidenceReference,
    "generator_draft": GeneratorDraft,
    "session_state": SessionState,
}


def main() -> None:
    SCHEMAS.mkdir(parents=True, exist_ok=True)
    for name, contract in CONTRACTS.items():
        path = SCHEMAS / f"{name}.schema.json"
        path.write_text(
            json.dumps(contract.model_json_schema(), ensure_ascii=False, indent=2)
            + "\n",
            encoding="utf-8",
        )
        print(f"Generated {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
