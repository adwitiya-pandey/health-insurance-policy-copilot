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

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"
CONTRACTS = {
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
