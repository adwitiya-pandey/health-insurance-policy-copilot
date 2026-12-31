from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Mapping

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _merge(base: dict[str, Any], override: Mapping[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, Mapping) and isinstance(merged.get(key), dict):
            merged[key] = _merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config(profile: str) -> dict[str, Any]:
    if profile not in {"local_cpu", "colab_t4"}:
        raise ValueError(f"Unknown runtime profile: {profile}")
    base_path = PROJECT_ROOT / "configs" / "base.yaml"
    with base_path.open("r", encoding="utf-8") as stream:
        config = yaml.safe_load(stream)
    if profile != "local_cpu":
        profile_path = PROJECT_ROOT / "configs" / f"{profile}.yaml"
        with profile_path.open("r", encoding="utf-8") as stream:
            config = _merge(config, yaml.safe_load(stream) or {})
    config["runtime"]["profile"] = profile
    return config


def configured_path(value: str, *, root: Path = PROJECT_ROOT) -> Path:
    expanded = os.path.expandvars(value)
    path = Path(expanded)
    return path if path.is_absolute() else root / path
