from __future__ import annotations

import random
import re
from collections import defaultdict
from pathlib import Path, PurePosixPath
from typing import Any, Mapping, Sequence


EXCLUDED_HINTS = {
    "possible_group_policy",
    "possible_rider_or_addendum",
    "possible_non_health",
    "possible_non_policy_or_out_of_scope",
}
EXCLUDED_FILENAME = re.compile(
    r"group|gmc|ghi|rider|add[-_ ]?on|addendum|endorsement|claim[-_ ]?form|"
    r"withdrawn|excluded[-_ ]?hospital|accident|burglary|cyber|credit[-_ ]?assure|"
    r"home[-_ ]|motor|travel",
    re.I,
)
WORD = re.compile(r"[a-z]+", re.I)
IGNORED_PRODUCT_WORDS = {
    "hdfc",
    "ergo",
    "health",
    "policy",
    "wording",
    "retail",
    "old",
    "new",
    "pw",
    "pdf",
    "updated",
    "revision",
}
SLICE_SEED = 20270101


def _excluded_reason(document: Mapping[str, Any]) -> str | None:
    hints = set(document.get("review_hints") or ())
    if hints & EXCLUDED_HINTS:
        return "manifest_hint:" + ",".join(sorted(hints & EXCLUDED_HINTS))
    filename = str(document.get("filename") or "")
    if EXCLUDED_FILENAME.search(filename):
        return "filename_hint:out_of_scope_signal"
    return None


def _stratum(document: Mapping[str, Any]) -> str:
    product = document.get("product")
    if product:
        return str(product).strip().casefold()
    words = [
        word.casefold()
        for word in WORD.findall(Path(str(document["filename"])).stem)
        if word.casefold() not in IGNORED_PRODUCT_WORDS and not word.isdigit()
    ]
    return " ".join(words[:2]) or "unclassified_filename"


def _stratified_sample(
    candidates: Sequence[Mapping[str, Any]],
    *,
    sample_size: int,
    seed: int,
) -> list[Mapping[str, Any]]:
    if sample_size < 0 or sample_size > len(candidates):
        raise ValueError("sample_size must be between zero and the eligible candidate count.")
    if sample_size == 0:
        return []
    strata: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for document in candidates:
        strata[_stratum(document)].append(document)
    allocations = {name: sample_size * len(items) // len(candidates) for name, items in strata.items()}
    remainder = sample_size - sum(allocations.values())
    tie_break = sorted(
        strata,
        key=lambda name: (-(sample_size * len(strata[name]) % len(candidates)), name),
    )
    for name in tie_break[:remainder]:
        allocations[name] += 1

    generator = random.Random(seed)
    selected = []
    for name in sorted(strata):
        items = sorted(strata[name], key=lambda item: str(item["doc_id"]))
        generator.shuffle(items)
        selected.extend(items[: allocations[name]])
    generator.shuffle(selected)
    return selected


def build_provisional_slice(
    manifest: Mapping[str, Any],
    *,
    sample_size: int = 20,
    seed: int = SLICE_SEED,
) -> dict[str, Any]:
    documents = manifest.get("documents")
    if not isinstance(documents, list):
        raise ValueError("Corpus manifest must contain a documents list.")
    policy_docs = [item for item in documents if item.get("source_type") == "policy"]
    regulatory_docs = [item for item in documents if item.get("source_type") == "regulatory"]
    excluded = [
        {"doc_id": item["doc_id"], "reason": reason}
        for item in policy_docs
        if (reason := _excluded_reason(item)) is not None
    ]
    eligible = [item for item in policy_docs if _excluded_reason(item) is None]
    if len(eligible) < sample_size:
        raise ValueError(
            f"Only {len(eligible)} eligible retail-health policy wordings; {sample_size} required."
        )
    if len(regulatory_docs) != 6:
        raise ValueError(f"D01 requires all 6 IRDAI documents, found {len(regulatory_docs)}.")
    selected_policy = _stratified_sample(eligible, sample_size=sample_size, seed=seed)
    selected = [
        {
            "doc_id": item["doc_id"],
            "source_type": item["source_type"],
            "filename": item["filename"],
            "relative_pdf_path": str(PurePosixPath("hdfc-ergo") / item["filename"]),
            "sha256": item["sha256"],
            "page_count": item["page_count"],
            "stratum": _stratum(item),
            "selection_reason": "eligible manifest/filename hints; stratified random sample",
            "audit_status": item.get("audit_status", "pending"),
            "quarantined": True,
            "identity_label": "PROVISIONAL - NOT OWNER AUDITED",
            "answering_enabled": False,
        }
        for item in selected_policy
    ]
    selected.extend(
        {
            "doc_id": item["doc_id"],
            "source_type": item["source_type"],
            "filename": item["filename"],
            "relative_pdf_path": str(PurePosixPath("irdai") / item["filename"]),
            "sha256": item["sha256"],
            "page_count": item["page_count"],
            "stratum": "irdai",
            "selection_reason": "all IRDAI documents included by D01",
            "audit_status": item.get("audit_status", "pending"),
            "quarantined": True,
            "identity_label": "PROVISIONAL - NOT OWNER AUDITED",
            "answering_enabled": False,
        }
        for item in sorted(regulatory_docs, key=lambda item: item["doc_id"])
    )
    return {
        "slice_version": "d01-provisional-v1",
        "seed": seed,
        "corpus_version": manifest.get("corpus_version"),
        "manifest_dataset_hash": manifest.get("dataset_hash"),
        "eligibility_rule": (
            "Filename and manifest hints only; exclude obvious group, rider/addendum, "
            "claim-form, and non-health files. Identity remains provisional."
        ),
        "eligible_policy_count": len(eligible),
        "excluded_policy_documents": excluded,
        "documents": selected,
        "answering_enabled": False,
        "identity_status": "provisional",
    }
