from __future__ import annotations

import json
from pathlib import Path

from clause_assist.contracts import (
    Answer,
    ChatFact,
    ChunkRecord,
    CorpusDocument,
    EvaluationCase,
    EvidenceReference,
    GeneratorDraft,
    GoldenMappingResult,
    GoldenReference,
    JudgeBatchManifest,
    JudgeInput,
    JudgeOutput,
    OwnerAuditCandidate,
    SessionState,
    SessionAnswer,
    SessionTurn,
)

SCHEMAS = {
    "answer": Answer,
    "chat_fact": ChatFact,
    "chunk_record": ChunkRecord,
    "corpus_document": CorpusDocument,
    "evaluation_case": EvaluationCase,
    "evidence_reference": EvidenceReference,
    "generator_draft": GeneratorDraft,
    "golden_mapping_result": GoldenMappingResult,
    "golden_reference": GoldenReference,
    "judge_batch_manifest": JudgeBatchManifest,
    "judge_input": JudgeInput,
    "judge_output": JudgeOutput,
    "owner_audit_candidate": OwnerAuditCandidate,
    "session_state": SessionState,
    "session_answer": SessionAnswer,
    "session_turn": SessionTurn,
}


def test_generated_json_schemas_match_contracts() -> None:
    root = Path(__file__).resolve().parents[1]
    for name, contract in SCHEMAS.items():
        schema_path = root / "schemas" / f"{name}.schema.json"
        assert json.loads(schema_path.read_text(encoding="utf-8")) == contract.model_json_schema()
