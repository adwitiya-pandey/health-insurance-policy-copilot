from __future__ import annotations

import hashlib
import json
import subprocess
import time
from pathlib import Path
from typing import Any, Literal

import psutil
import yaml
from pydantic import BaseModel, Field, ConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Component(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    status: Literal["implemented", "optional_dependency_missing", "planned_only"]
    implemented: bool = False


REGISTRY: dict[str, dict[str, Component]] = {
    "parser": {
        "pdfplumber_thin_border": Component(name="pdfplumber_thin_border", status="planned_only"),
        "pdfplumber_default": Component(name="pdfplumber_default", status="implemented"),
        "pypdf": Component(name="pypdf", status="implemented"),
        "pypdfium2": Component(name="pypdfium2", status="implemented"),
        "pymupdf": Component(name="pymupdf", status="optional_dependency_missing"),
        "infinity": Component(name="infinity", status="optional_dependency_missing"),
        "docling": Component(name="docling", status="planned_only"),
    },
    "chunker": {
        "clause_exception_bundle": Component(name="clause_exception_bundle", status="implemented"),
        "clause_boundary": Component(name="clause_boundary", status="implemented"),
        "table_aware": Component(name="table_aware", status="implemented"),
        "section_window": Component(name="section_window", status="implemented"),
        "hybrid": Component(name="hybrid", status="implemented"),
        "fixed_window": Component(name="fixed_window", status="implemented"),
    },
    "embedder": {
        "Qwen/Qwen3-Embedding-0.6B": Component(name="Qwen/Qwen3-Embedding-0.6B", status="optional_dependency_missing"),
        "BAAI/bge-m3": Component(name="BAAI/bge-m3", status="optional_dependency_missing"),
        "harrier-oss-v1-0.6b": Component(name="harrier-oss-v1-0.6b", status="optional_dependency_missing"),
        "nomic-embed-text-v1.5": Component(name="nomic-embed-text-v1.5", status="optional_dependency_missing"),
        "snowflake-arctic-embed-m-v1.5": Component(name="snowflake-arctic-embed-m-v1.5", status="optional_dependency_missing"),
        "BAAI/bge-small-en-v1.5": Component(name="BAAI/bge-small-en-v1.5", status="optional_dependency_missing"),
    },
    "lexical_index": {
        "qdrant_bm25": Component(name="qdrant_bm25", status="implemented"),
        "sqlite_fts5_bm25": Component(name="sqlite_fts5_bm25", status="planned_only"),
        "rank_bm25_okapi": Component(name="rank_bm25_okapi", status="implemented"),
        "rank_bm25_l": Component(name="rank_bm25_l", status="implemented"),
        "rank_bm25_plus": Component(name="rank_bm25_plus", status="implemented"),
        "none": Component(name="none", status="implemented"),
    },
    "vector_index": {
        "qdrant_hnsw": Component(name="qdrant_hnsw", status="implemented"),
        "qdrant_exact": Component(name="qdrant_exact", status="implemented"),
        "numpy_exact": Component(name="numpy_exact", status="implemented"),
        "faiss_flat": Component(name="faiss_flat", status="planned_only"),
        "faiss_hnsw": Component(name="faiss_hnsw", status="planned_only"),
        "faiss_ivf": Component(name="faiss_ivf", status="planned_only"),
        "pgvector_hnsw": Component(name="pgvector_hnsw", status="planned_only"),
        "pgvector_ivfflat": Component(name="pgvector_ivfflat", status="planned_only"),
        "chroma": Component(name="chroma", status="planned_only"),
        "lancedb": Component(name="lancedb", status="planned_only"),
    },
    "retrieval": {
        "dense_only": Component(name="dense_only", status="implemented"),
        "sparse_only": Component(name="sparse_only", status="implemented"),
        "hybrid_rrf": Component(name="hybrid_rrf", status="implemented"),
        "hybrid_weighted": Component(name="hybrid_weighted", status="implemented"),
    },
    "reranker": {
        "none": Component(name="none", status="implemented"),
        "BAAI/bge-reranker-v2-m3": Component(name="BAAI/bge-reranker-v2-m3", status="planned_only"),
        "Qwen3-Reranker-0.6B": Component(name="Qwen3-Reranker-0.6B", status="planned_only"),
        "gte-reranker-modernbert-base": Component(name="gte-reranker-modernbert-base", status="planned_only"),
    },
    "augmenter": {
        "policy_first": Component(name="policy_first", status="implemented"),
        "score_order": Component(name="score_order", status="implemented"),
        "grouped_parent": Component(name="grouped_parent", status="implemented"),
    },
    "generator": {
        "exact_sompoa_gguf": Component(name="exact_sompoa_gguf", status="optional_dependency_missing"),
        "stock_qwen35_gguf": Component(name="stock_qwen35_gguf", status="planned_only"),
        "smaller_qwen_gguf": Component(name="smaller_qwen_gguf", status="planned_only"),
        "evidence_only": Component(name="evidence_only", status="implemented"),
        "mock": Component(name="mock", status="implemented"),
    },
    "runtime_profile": {
        "local_cpu": Component(name="local_cpu", status="implemented"),
        "local_safe": Component(name="local_safe", status="implemented"),
        "colab_t4": Component(name="colab_t4", status="optional_dependency_missing"),
    },
}


class ExperimentConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    parser: dict[str, Any]
    chunker: dict[str, Any]
    embedder: dict[str, Any]
    lexical_index: dict[str, Any]
    vector_index: dict[str, Any]
    retrieval: dict[str, Any]
    reranker: dict[str, Any]
    augmenter: dict[str, Any]
    generator: dict[str, Any]
    runtime_profile: str
    seed: int = 20270101
    output_dir: str = "reports/runs"


def deep_resolve(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: deep_resolve(item) for key, item in value.items()}
    if isinstance(value, list):
        return [deep_resolve(item) for item in value]
    return value


def load_experiment(path: str | Path) -> ExperimentConfig:
    with Path(path).open("r", encoding="utf-8") as stream:
        data = yaml.safe_load(stream) or {}
    config = ExperimentConfig.model_validate(deep_resolve(data))
    for stage in ("parser", "chunker", "embedder", "lexical_index", "vector_index",
                  "retrieval", "reranker", "augmenter", "generator", "runtime_profile"):
        if stage == "runtime_profile":
            value = config.runtime_profile
            allowed = REGISTRY[stage]
        else:
            value = config.model_dump()[stage].get("type")
            allowed = REGISTRY[stage]
        if value not in allowed:
            raise ValueError(f"Invalid {stage} switch: {value}")
        if allowed[value].status == "planned_only":
            raise ValueError(f"{stage} switch '{value}' is planned only")
    return config


def config_hash(config: ExperimentConfig) -> str:
    payload = json.dumps(config.model_dump(), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def index_identity(config: ExperimentConfig) -> str:
    payload = {
        "parser": config.parser,
        "chunker": config.chunker,
        "embedder": config.embedder,
        "lexical": config.lexical_index,
        "vector": config.vector_index,
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:12]


def collection_name(prefix: str, config: ExperimentConfig) -> str:
    return f"{prefix}_{index_identity(config)}"


def git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (subprocess.SubprocessError, FileNotFoundError):
        return "unknown"


def run_manifest(config: ExperimentConfig, run_kind: str, output_dir: str | Path) -> dict[str, Any]:
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    resolved = config.model_dump()
    manifest = {
        "run_kind": run_kind,
        "resolved_config": resolved,
        "config_hash": config_hash(config),
        "git_commit": git_commit(),
        "component_names": {
            stage: config.model_dump()[stage].get("type") if stage != "runtime_profile" else config.runtime_profile
            for stage in ("parser", "chunker", "embedder", "lexical_index", "vector_index",
                          "retrieval", "reranker", "augmenter", "generator", "runtime_profile")
        },
        "dataset_version": "synthetic-v1",
        "corpus_fixture_version": "none",
        "runtime_profile": config.runtime_profile,
        "start_time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "duration_seconds": 0,
        "memory_reading": {"rss_bytes": psutil.Process().memory_info().rss},
        "output_paths": [str(destination)],
        "implemented_components": [],
        "planned_only_components": [],
    }
    path = destination / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def list_components() -> dict[str, dict[str, str]]:
    return {
        stage: {name: component.status for name, component in components.items()}
        for stage, components in REGISTRY.items()
    }
