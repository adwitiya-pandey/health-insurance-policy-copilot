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

SCHEMAS = {
    "answer": Answer,
    "chunk_record": ChunkRecord,
    "corpus_document": CorpusDocument,
    "evaluation_case": EvaluationCase,
    "evidence_reference": EvidenceReference,
    "generator_draft": GeneratorDraft,
    "session_state": SessionState,
}


def test_generated_json_schemas_match_contracts() -> None:
    root = Path(__file__).resolve().parents[1]
    for name, contract in SCHEMAS.items():
        schema_path = root / "schemas" / f"{name}.schema.json"
        assert json.loads(schema_path.read_text(encoding="utf-8")) == contract.model_json_schema()
