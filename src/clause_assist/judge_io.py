from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from pydantic import ValidationError

from clause_assist.contracts import JudgeBatchManifest, JudgeInput, JudgeOutput


def canonical_hash(payload: Any) -> str:
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def export_judge_batch(
    *,
    run_id: str,
    cases: Sequence[dict[str, Any]],
    dataset_hash: str,
    config_hash: str,
    judge_prompt_version: str,
    output_dir: Path,
) -> JudgeBatchManifest:
    rows = []
    seen: set[str] = set()
    for case in cases:
        case_id = str(case["case_id"])
        if case_id in seen:
            raise ValueError(f"Duplicate case_id in judge export: {case_id}")
        seen.add(case_id)
        input_hash = canonical_hash(case)
        rows.append(JudgeInput(case_id=case_id, input_hash=input_hash, case_payload=case))
    manifest = JudgeBatchManifest(
        run_id=run_id,
        dataset_hash=dataset_hash,
        config_hash=config_hash,
        judge_prompt_version=judge_prompt_version,
        case_ids=[row.case_id for row in rows],
        input_hashes={row.case_id: row.input_hash for row in rows},
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    inputs_path = output_dir / "judge_inputs.jsonl"
    inputs_path.write_text(
        "".join(row.model_dump_json() + "\n" for row in rows),
        encoding="utf-8",
    )
    manifest_path = output_dir / "judge_manifest.json"
    manifest_path.write_text(manifest.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return manifest


def import_judge_outputs(
    *,
    expected_hashes: dict[str, str],
    output_lines: Sequence[str],
) -> dict[str, Any]:
    parsed: list[JudgeOutput] = []
    malformed: list[dict[str, str]] = []
    for index, line in enumerate(output_lines, start=1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
            parsed.append(JudgeOutput.model_validate(value))
        except (json.JSONDecodeError, ValidationError, TypeError) as exc:
            malformed.append({"line": str(index), "reason": f"{type(exc).__name__}: {exc}"})

    counts = Counter(item.case_id for item in parsed)
    by_id = {item.case_id: item for item in parsed if counts[item.case_id] == 1}
    expected_ids = set(expected_hashes)
    extras = sorted(set(counts) - expected_ids)
    records = []
    for case_id in sorted(expected_ids):
        count = counts[case_id]
        if count == 0:
            records.append({"case_id": case_id, "scored": False, "reason": "missing_output", "score": None, "passed": None})
            continue
        if count > 1:
            records.append({"case_id": case_id, "scored": False, "reason": "duplicate_output", "score": None, "passed": None})
            continue
        output = by_id[case_id]
        if output.input_hash != expected_hashes[case_id]:
            records.append({"case_id": case_id, "scored": False, "reason": "input_hash_mismatch", "score": None, "passed": None})
            continue
        records.append(
            {
                "case_id": case_id,
                "scored": True,
                "reason": None,
                "score": output.score,
                "passed": output.passed,
            }
        )
    return {
        "records": records,
        "denominator": len(expected_hashes),
        "scored_count": sum(record["scored"] for record in records),
        "unscored_count": sum(not record["scored"] for record in records),
        "extra_case_ids": extras,
        "malformed_outputs": malformed,
    }


def import_judge_file(expected_hashes: dict[str, str], path: Path) -> dict[str, Any]:
    return import_judge_outputs(
        expected_hashes=expected_hashes,
        output_lines=path.read_text(encoding="utf-8").splitlines(),
    )
