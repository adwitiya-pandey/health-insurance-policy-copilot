from clause_assist.corpus_selection import build_provisional_slice


def test_d01_slice_is_seeded_stratified_and_provisional() -> None:
    policy = [
        {
            "doc_id": f"policy:{index}",
            "source_type": "policy",
            "filename": f"health-plan-{index}.pdf",
            "sha256": f"{index:064x}",
            "page_count": 10,
            "review_hints": ["policy_scope_and_identity_review"],
            "audit_status": "pending",
        }
        for index in range(24)
    ]
    policy.extend(
        [
            {
                **policy[0],
                "doc_id": "policy:group",
                "filename": "group-health.pdf",
                "review_hints": ["possible_group_policy"],
            },
            {
                **policy[1],
                "doc_id": "policy:rider",
                "filename": "health-rider.pdf",
                "review_hints": ["possible_rider_or_addendum"],
            },
        ]
    )
    regulatory = [
        {
            "doc_id": f"regulatory:{index}",
            "source_type": "regulatory",
            "filename": f"irdai-{index}.pdf",
            "sha256": f"{index + 100:064x}",
            "page_count": 2,
            "audit_status": "pending",
        }
        for index in range(6)
    ]
    manifest = {
        "corpus_version": "test",
        "dataset_hash": "0" * 64,
        "documents": policy + regulatory,
    }

    first = build_provisional_slice(manifest, seed=7)
    second = build_provisional_slice(manifest, seed=7)

    assert first == second
    assert first["eligible_policy_count"] == 24
    assert sum(item["source_type"] == "policy" for item in first["documents"]) == 20
    assert sum(item["source_type"] == "regulatory" for item in first["documents"]) == 6
    assert all(item["quarantined"] for item in first["documents"])
    assert all(not item["answering_enabled"] for item in first["documents"])
    assert all(item["identity_label"].startswith("PROVISIONAL") for item in first["documents"])
