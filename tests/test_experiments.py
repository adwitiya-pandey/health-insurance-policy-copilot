import json
from pathlib import Path

import pytest

from clause_assist.experiments import (
    collection_name,
    config_hash,
    index_identity,
    list_components,
    load_experiment,
)


ROOT = Path(__file__).resolve().parents[1]
EXPERIMENTS = ROOT / "configs" / "experiments"


def test_every_example_experiment_validates():
    hashes = set()
    for path in sorted(EXPERIMENTS.glob("*.yaml")):
        config = load_experiment(path)
        hashes.add(config_hash(config))
    assert len(hashes) == 9


def test_invalid_switch_rejected():
    path = EXPERIMENTS / "evidence_only.yaml"
    config = load_experiment(path)
    data = config.model_dump()
    data["reranker"]["type"] = "not_a_reranker"
    destination = ROOT / "reports" / "runs" / "invalid.yaml"
    destination.parent.mkdir(parents=True, exist_ok=True)
    import yaml
    destination.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid reranker"):
        load_experiment(destination)


def test_index_and_collection_identity_change_with_component_config():
    base = load_experiment(EXPERIMENTS / "baseline_pdfplumber_hybrid.yaml")
    sparse = load_experiment(EXPERIMENTS / "sparse_only.yaml")
    assert index_identity(base) != index_identity(sparse)
    assert collection_name("policy", base) != collection_name("policy", sparse)


def test_component_registry_reports_statuses():
    components = list_components()
    assert "qdrant_bm25" in components["lexical_index"]
    assert components["generator"]["evidence_only"] == "implemented"
