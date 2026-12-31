from __future__ import annotations

import json

import pytest

from clause_assist.judge_io import (
    canonical_hash,
    export_judge_batch,
    import_judge_file,
    import_judge_outputs,
)


def _output(case_id: str, input_hash: str, score: float = 1.0) -> str:
    return json.dumps(
        {
            "case_id": case_id,
            "input_hash": input_hash,
            "passed": score >= 0.5,
            "score": score,
            "rationale": "Synthetic fixture",
        }
    )


def test_export_writes_hashed_cases_and_rejects_duplicate_case_ids(tmp_path) -> None:
    cases = [{"case_id": "case-1", "question": "Synthetic question"}]
    manifest = export_judge_batch(
        run_id="run-synthetic",
        cases=cases,
        dataset_hash="a" * 64,
        config_hash="b" * 64,
        judge_prompt_version="synthetic-v1",
        output_dir=tmp_path,
    )
    assert manifest.case_ids == ["case-1"]
    assert manifest.input_hashes["case-1"] == canonical_hash(cases[0])
    assert (tmp_path / "judge_inputs.jsonl").read_text(encoding="utf-8").count("\n") == 1
    with pytest.raises(ValueError, match="Duplicate case_id"):
        export_judge_batch(
            run_id="run-synthetic",
            cases=[*cases, *cases],
            dataset_hash="a" * 64,
            config_hash="b" * 64,
            judge_prompt_version="synthetic-v1",
            output_dir=tmp_path / "duplicate",
        )


def test_import_counts_missing_duplicate_extra_and_hash_mismatched_cases(tmp_path) -> None:
    expected = {
        "valid": "1" * 64,
        "duplicate": "2" * 64,
        "missing": "3" * 64,
        "mismatch": "4" * 64,
    }
    lines = [
        _output("valid", expected["valid"], 0.8),
        _output("duplicate", expected["duplicate"]),
        _output("duplicate", expected["duplicate"]),
        _output("mismatch", "5" * 64),
        _output("extra", "6" * 64),
    ]
    path = tmp_path / "judge_outputs.jsonl"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    result = import_judge_file(expected, path)
    records = {record["case_id"]: record for record in result["records"]}
    assert result["denominator"] == 4
    assert result["scored_count"] == 1
    assert result["unscored_count"] == 3
    assert records["valid"]["score"] == 0.8
    assert records["duplicate"]["reason"] == "duplicate_output"
    assert records["missing"]["reason"] == "missing_output"
    assert records["mismatch"]["reason"] == "input_hash_mismatch"
    assert result["extra_case_ids"] == ["extra"]


def test_import_marks_invalid_schema_rows_malformed_and_keeps_case_unscored() -> None:
    result = import_judge_outputs(
        expected_hashes={"case-1": "a" * 64},
        output_lines=[
            json.dumps(
                {
                    "case_id": "case-1",
                    "input_hash": "a" * 64,
                    "passed": True,
                    "score": 2.0,
                    "rationale": "Out of range",
                }
            ),
            "not-json",
        ],
    )
    assert result["scored_count"] == 0
    assert result["records"][0]["reason"] == "missing_output"
    assert [item["line"] for item in result["malformed_outputs"]] == ["1", "2"]
