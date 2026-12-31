from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psutil
import yaml

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_HDFC = 92
EXPECTED_IRDAI = 6
EXPECTED_TOTAL = EXPECTED_HDFC + EXPECTED_IRDAI


def check(name: str, status: str, expected: Any, observed: Any, blocking: bool) -> dict[str, Any]:
    return {
        "check_id": name,
        "status": status,
        "expected": expected,
        "observed": observed,
        "blocking": blocking,
    }


def run(profile: str, stage: str, configured_corpus: Path) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    branch = subprocess.run(
        ["git", "-C", str(ROOT), "branch", "--show-current"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=10,
        check=True,
    ).stdout.strip()
    checks.append(check("git_feature_branch", "pass" if branch != "main" else "fail", "not main", branch, True))
    for key in ("PYTHONUTF8", "GIT_PAGER"):
        expected = "1" if key == "PYTHONUTF8" else "cat"
        actual = os.environ.get(key)
        checks.append(check(f"environment_{key.lower()}", "pass" if actual == expected else "fail", expected, actual, True))
    for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE"):
        actual = os.environ.get(key)
        checks.append(check(f"environment_{key.lower()}", "pass" if actual == "1" else "fail", "1", actual, True))
    unicode_smoke = "₹ ✓ √ देवनागरी".encode("utf-8").decode("utf-8")
    checks.append(check("utf8_smoke", "pass", "round trip", unicode_smoke, True))

    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("CREATE VIRTUAL TABLE preflight_fts USING fts5(value)")
        conn.execute("INSERT INTO preflight_fts(value) VALUES ('clause evidence')")
        result = conn.execute("SELECT value FROM preflight_fts WHERE preflight_fts MATCH 'evidence'").fetchone()
        fts_status = "pass" if result == ("clause evidence",) else "fail"
    except sqlite3.DatabaseError as exc:
        fts_status = "fail"
        result = str(exc)
    finally:
        conn.close()
    checks.append(check("sqlite_fts5", fts_status, "create and query FTS5", result, True))

    hdfc_files = sorted((configured_corpus / "hdfc-ergo").glob("*.pdf"))
    irdai_files = sorted((configured_corpus / "irdai").glob("*.pdf"))
    counts = {"hdfc_ergo": len(hdfc_files), "irdai": len(irdai_files), "total": len(hdfc_files) + len(irdai_files)}
    status = "pass" if counts == {"hdfc_ergo": EXPECTED_HDFC, "irdai": EXPECTED_IRDAI, "total": EXPECTED_TOTAL} else "fail"
    checks.append(check("corpus_pdf_split", status, {"hdfc_ergo": 92, "irdai": 6, "total": 98}, counts, True))
    checks.append(check("corpus_count_delta_from_frozen_baseline", "advisory", "original baseline 83; launch override 98", "98 expected by Run 1 override; requirements.md remains unchanged", False))

    skills = [
        ROOT / ".agents" / "skills" / "code-review" / "SKILL.md",
        ROOT / ".agents" / "skills" / "evaluation" / "SKILL.md",
    ]
    skill_status = all(path.is_file() and path.read_text(encoding="utf-8").startswith("---\n") for path in skills)
    checks.append(check("skill_frontmatter", "pass" if skill_status else "fail", "both skill files with YAML frontmatter", [str(p.relative_to(ROOT)) for p in skills if p.is_file()], True))
    lock_present = (ROOT / "uv.lock").is_file()
    checks.append(check("uv_lock_present", "pass" if lock_present else "fail", "uv.lock exists", lock_present, True))
    uv = shutil.which("uv")
    if lock_present and uv:
        lock_check = subprocess.run(
            [uv, "lock", "--check", "--offline"],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
            check=False,
        )
        checks.append(check("uv_lock_consistency", "pass" if lock_check.returncode == 0 else "fail", "uv lock --check --offline exits 0", {"returncode": lock_check.returncode, "output": (lock_check.stdout + lock_check.stderr)[:2000]}, True))
    else:
        checks.append(check("uv_lock_consistency", "fail", "uv and uv.lock available", {"uv": uv, "lock_present": lock_present}, True))
    config_files = [ROOT / "configs" / "base.yaml", ROOT / "configs" / f"{profile}.yaml"]
    try:
        loaded_configs = [yaml.safe_load(path.read_text(encoding="utf-8")) for path in config_files]
        config_status = "pass" if all(isinstance(item, dict) for item in loaded_configs) else "fail"
    except (OSError, yaml.YAMLError) as exc:
        loaded_configs = f"{type(exc).__name__}: {exc}"
        config_status = "fail"
    checks.append(check("profile_configs", config_status, "valid base and profile YAML", [str(path.relative_to(ROOT)) for path in config_files], True))
    checks.append(check("platform", "pass" if os.name == "nt" else "fail", "native Windows", {"platform": platform.platform(), "windows_version": platform.version()}, True))
    checks.append(check("python", "pass", "supported Python", {"version": platform.python_version(), "executable": sys.executable}, False))
    memory = psutil.virtual_memory()
    checks.append(check("memory", "pass", "host memory recorded", {"total_bytes": memory.total, "available_bytes": memory.available}, False))
    checks.append(check("cpu", "pass", "physical and logical core count", {"physical": psutil.cpu_count(logical=False), "logical": psutil.cpu_count(logical=True)}, False))
    disk = shutil.disk_usage(ROOT)
    checks.append(check("disk_space", "pass", "free disk space recorded", {"total_bytes": disk.total, "free_bytes": disk.free}, False))
    checks.append(check("avx2", "advisory", "detected without adding dependency or unknown", "not probed; no supported built-in Windows API in this script", False))

    cli = os.environ.get("CLAUSE_ASSIST_AGENT_CLI")
    if cli:
        executable = shutil.which(cli) if not Path(cli).is_file() else cli
        if executable:
            proc = subprocess.run(
                [executable, "--help"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=15,
                check=False,
            )
            checks.append(check("configured_agent_cli_help", "pass" if proc.returncode == 0 else "fail", "help exits 0", {"returncode": proc.returncode, "output": (proc.stdout + proc.stderr)[:2000]}, proc.returncode != 0))
        else:
            checks.append(check("configured_agent_cli", "fail", "configured executable resolves", cli, True))
    else:
        checks.append(check("ide_hosted_agent_cli", "advisory", "inspect only if explicitly configured", "No CLAUSE_ASSIST_AGENT_CLI configured; IDE-hosted agent", False))

    if stage != "bootstrap":
        manifest_path = ROOT / "reports" / "corpus" / "manifest.json"
        pointer_path = ROOT / "artifacts" / "indexes" / f"current_{profile}.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else None
        expected_sources = [
            ("policy", configured_corpus / "hdfc-ergo"),
            ("regulatory", configured_corpus / "irdai"),
        ]
        actual_files = {
            (source_type, path.name)
            for source_type, folder in expected_sources
            for path in folder.glob("*.pdf")
        }
        manifest_files = {
            (item.get("source_type"), item.get("filename"))
            for item in (manifest or {}).get("documents", [])
        }
        manifest_complete = (
            manifest is not None
            and len(manifest["documents"]) == EXPECTED_TOTAL
            and len({item.get("doc_id") for item in manifest["documents"]}) == EXPECTED_TOTAL
            and manifest_files == actual_files
            and all(
                re.fullmatch(r"[a-f0-9]{64}", item.get("sha256", "")) and item.get("audit_status")
                for item in manifest["documents"]
            )
        )
        checks.append(check("manifest_coverage_hash_audit", "pass" if manifest_complete else "fail", "98 exact files with SHA-256 and audit status", {"documents": len((manifest or {}).get("documents", [])), "actual_files": len(actual_files), "dataset_hash": (manifest or {}).get("dataset_hash")}, True))
        pointer = json.loads(pointer_path.read_text(encoding="utf-8")) if pointer_path.is_file() else None
        pointer_ready = (
            pointer is not None
            and pointer.get("profile") == profile
            and pointer.get("status") == "ready"
            and pointer.get("corpus_version") == (manifest or {}).get("corpus_version")
            and pointer.get("chunk_count", 0) > 0
        )
        checks.append(check("profile_index_pointer", "pass" if pointer_ready else "fail", "ready, profile-scoped pointer matching corpus and non-empty chunk set", pointer, True))
        retrievable_docs = [
            item
            for item in (manifest or {}).get("documents", [])
            if item.get("audit_status") == "audited" and not item.get("quarantined")
        ]
        visible_hashes: dict[str, list[str]] = {}
        for item in retrievable_docs:
            visible_hashes.setdefault(item["sha256"], []).append(item["doc_id"])
        visible_duplicates = [ids for ids in visible_hashes.values() if len(ids) > 1]
        checks.append(check("no_unresolved_duplicate_exposure", "pass" if not visible_duplicates else "fail", "no duplicate identity exposed to retrieval", visible_duplicates, True))
        index_file = ROOT / (pointer or {}).get("index_path", "") if pointer else None
        index_file_exists = bool(index_file and index_file.is_file())
        checks.append(check("lexical_index_file", "pass" if index_file_exists else "fail", "pointer target exists", str(index_file) if index_file_exists else (pointer or {}).get("index_path"), True))
        chunks_path = ROOT / "artifacts" / "corpus" / "chunks.jsonl"
        chunk_count = 0
        invalid_chunks = []
        if chunks_path.is_file():
            for line_number, line in enumerate(chunks_path.read_text(encoding="utf-8").splitlines(), start=1):
                if not line.strip():
                    continue
                chunk_count += 1
                chunk = json.loads(line)
                required = ("doc_id", "source_type", "section_path", "clause_id", "pdf_page_start", "pdf_page_end")
                if any(not chunk.get(key) for key in required):
                    invalid_chunks.append(line_number)
        checks.append(check("retrievable_chunk_metadata", "pass" if chunk_count and not invalid_chunks else "fail", "every retrievable chunk has doc_id/source/qualified section/clause/page", {"chunk_count": chunk_count, "invalid_lines": invalid_chunks[:20]}, True))
        schemas_match = True
        from clause_assist.contracts import Answer, ChunkRecord, CorpusDocument, EvaluationCase, EvidenceReference, GeneratorDraft, SessionState
        for name, contract in {
            "answer": Answer,
            "chunk_record": ChunkRecord,
            "corpus_document": CorpusDocument,
            "evaluation_case": EvaluationCase,
            "evidence_reference": EvidenceReference,
            "generator_draft": GeneratorDraft,
            "session_state": SessionState,
        }.items():
            schema_path = ROOT / "schemas" / f"{name}.schema.json"
            if not schema_path.is_file() or json.loads(schema_path.read_text(encoding="utf-8")) != contract.model_json_schema():
                schemas_match = False
        checks.append(check("generated_schema_drift", "pass" if schemas_match else "fail", "all generated schema files match Pydantic contracts", schemas_match, True))
        try:
            field_schema = yaml.safe_load((ROOT / "field_schema.yaml").read_text(encoding="utf-8"))
            groups = (
                "identity_fields",
                "modifier_fields",
                "claim_context_fields",
                "continuity_fields",
                "health_and_event_fields",
                "cost_sharing_fields",
            )
            field_schema_loaded = (
                isinstance(field_schema, dict)
                and field_schema.get("version") == 1
                and all(field_schema[group] for group in groups)
            )
            field_ids = (
                [field["id"] for group in groups for field in field_schema[group]]
                if field_schema_loaded
                else []
            )
            field_schema_loaded = field_schema_loaded and len(field_ids) == len(set(field_ids))
        except (OSError, yaml.YAMLError, KeyError, TypeError):
            field_schema_loaded = False
        checks.append(check("field_schema_loads", "pass" if field_schema_loaded else "fail", "field_schema.yaml parses with version 1", field_schema_loaded, True))
        hf_cache = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")) / "hub"
        cached_embedder = hf_cache.is_dir() and any(
            item.is_dir() and "bge-small-en-v1.5" in item.name.lower()
            for item in hf_cache.iterdir()
        )
        checks.append(check("tier_a_embedder_cache", "pass" if cached_embedder else "SKIPPED_NOT_CACHED", "only check local cache; no download", str(hf_cache) if cached_embedder else "no BAAI/bge-small-en-v1.5 cache found", False))
        if stage == "acceptance":
            prompt_dir = ROOT / "src" / "clause_assist" / "generation" / "prompts"
            prompt_files = [path.name for path in prompt_dir.glob("*") if path.is_file() and path.name != ".gitkeep"]
            checks.append(check("prompt_files", "pass" if prompt_files else "fail", "prompt files present with hashes", prompt_files, True))
            checks.append(check("generator_model", "fail", "pinned local model file configured and hash-verified", "Run 1 does not configure or cache a generator model", True))
            checks.append(check("offline_network_smoke", "fail", "zero external requests evidenced", "not run in Run 1", True))

    return {
        "profile": profile,
        "stage": stage,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "python": sys.version,
        "branch": branch,
        "corpus_root": str(configured_corpus),
        "checks": checks,
        "passed": all(item["status"] in ("pass", "advisory", "SKIPPED_NOT_CACHED", "SKIPPED_PROFILE") for item in checks if item["blocking"]),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", required=True, choices=["local_cpu", "colab_t4"])
    parser.add_argument("--stage", required=True, choices=["bootstrap", "retrieval", "acceptance"])
    parser.add_argument("--json", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, default=ROOT / "data" / "raw")
    args = parser.parse_args()
    corpus = args.corpus if args.corpus.is_absolute() else ROOT / args.corpus
    report = run(args.profile, args.stage, corpus)
    output = args.json if args.json.is_absolute() else ROOT / args.json
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    markdown = output.with_suffix(".md")
    lines = [f"# Preflight: {args.profile} / {args.stage}", "", f"Result: {'PASS' if report['passed'] else 'FAIL'}", "", "| Check | Status | Expected | Observed |", "| --- | --- | --- | --- |"]
    for item in report["checks"]:
        lines.append(f"| {item['check_id']} | {item['status']} | {item['expected']} | {item['observed']} |")
    markdown.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{'PASS' if report['passed'] else 'FAIL'}: {output.relative_to(ROOT) if output.is_relative_to(ROOT) else output}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
