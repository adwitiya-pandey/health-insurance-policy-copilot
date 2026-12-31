from pathlib import Path

import yaml


def test_field_schema_has_unique_ids_and_declared_groups() -> None:
    path = Path(__file__).resolve().parents[1] / "field_schema.yaml"
    schema = yaml.safe_load(path.read_text(encoding="utf-8"))
    groups = (
        "identity_fields",
        "modifier_fields",
        "claim_context_fields",
        "continuity_fields",
        "health_and_event_fields",
        "cost_sharing_fields",
    )
    fields = [field for group in groups for field in schema[group]]
    ids = [field["id"] for field in fields]

    assert schema["version"] == 1
    assert len(ids) == len(set(ids))
    assert all(field.get("control") and field.get("label") for field in fields)
