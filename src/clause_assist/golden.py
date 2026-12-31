from __future__ import annotations

from typing import Any, Sequence

from pydantic import ValidationError

from clause_assist.contracts import GoldenMappingResult, GoldenReference


def validate_golden_intake(
    rows: Sequence[dict[str, Any]],
) -> list[GoldenReference]:
    references = []
    for index, row in enumerate(rows, start=1):
        try:
            references.append(GoldenReference.model_validate(row))
        except ValidationError as exc:
            raise ValueError(f"Golden reference row {index} is invalid: {exc}") from exc
    return references


def map_golden_reference(
    reference: GoldenReference,
    *,
    manifest_documents: list[dict[str, Any]],
    chunks: list[dict[str, Any]],
) -> GoldenMappingResult:
    if reference.identifier_kind == "filename":
        matched = [
            document
            for document in manifest_documents
            if document.get("filename") == reference.identifier_value
        ]
    else:
        matched = [
            document
            for document in manifest_documents
            if document.get("uin") == reference.identifier_value
        ]

    doc_ids = sorted({str(document["doc_id"]) for document in matched if document.get("doc_id")})
    if not doc_ids:
        return GoldenMappingResult(
            status="quarantined_zero_match",
            reason="Exact filename or UIN matched no manifest record.",
        )
    if len(doc_ids) != 1:
        return GoldenMappingResult(
            status="quarantined_multiple_matches",
            candidate_doc_ids=doc_ids,
            reason="Exact filename or UIN matched multiple manifest identities.",
        )
    document = next(item for item in matched if item.get("doc_id") == doc_ids[0])
    if document.get("audit_status") != "audited" or document.get("quarantined") is not False:
        return GoldenMappingResult(
            status="quarantined_not_audited",
            candidate_doc_ids=doc_ids,
            reason="Golden mapping requires one audited, non-quarantined doc_id.",
        )

    matching_chunks = set()
    for chunk in chunks:
        page_start = chunk.get("pdf_page_start")
        page_end = chunk.get("pdf_page_end")
        if (
            chunk.get("doc_id") == doc_ids[0]
            and chunk.get("section_path") == reference.section_path
            and chunk.get("clause_id") == reference.clause_id
            and isinstance(page_start, int)
            and isinstance(page_end, int)
            and page_start <= reference.pdf_page <= page_end
        ):
            matching_chunks.add(str(chunk["chunk_id"]))
    matching_chunks = sorted(matching_chunks)
    if not matching_chunks:
        return GoldenMappingResult(
            status="quarantined_reference_missing",
            candidate_doc_ids=doc_ids,
            reason="Exact section, clause, and PDF page reference matched no parsed chunk.",
        )
    return GoldenMappingResult(status="mapped", doc_id=doc_ids[0], chunk_ids=matching_chunks)
