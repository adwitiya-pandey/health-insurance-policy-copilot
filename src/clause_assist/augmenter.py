from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from clause_assist.answering import assign_citation_aliases
from clause_assist.contracts import EvidenceReference
from clause_assist.retrieval import RerankedHit


class IncompleteEvidenceError(ValueError):
    pass


@dataclass(frozen=True)
class ContextEvidence:
    reference: EvidenceReference
    excerpt_text: str


@dataclass(frozen=True)
class ContextPackage:
    evidence: tuple[ContextEvidence, ...]
    rendered_context: str

    @property
    def citation_ids(self) -> set[str]:
        return {item.reference.citation_id for item in self.evidence}


class ContextBuilder:
    def __init__(
        self,
        *,
        max_context_chars: int = 24000,
        max_per_pool: int = 8,
    ) -> None:
        if max_context_chars < 1 or max_per_pool < 1:
            raise ValueError("Context limits must be positive.")
        self.max_context_chars = max_context_chars
        self.max_per_pool = max_per_pool

    def build(
        self,
        policy_hits: Sequence[RerankedHit],
        regulatory_hits: Sequence[RerankedHit],
    ) -> ContextPackage:
        if not policy_hits:
            raise IncompleteEvidenceError("No selected-policy evidence was retrieved.")
        if not regulatory_hits:
            raise IncompleteEvidenceError("No IRDAI evidence was retrieved.")
        if any(item.hit.chunk.source_type != "policy" for item in policy_hits):
            raise ValueError("The policy context pool contains a non-policy chunk.")
        if any(item.hit.chunk.source_type != "regulatory" for item in regulatory_hits):
            raise ValueError("The regulatory context pool contains a non-regulatory chunk.")

        selected_hits = []
        used_chars = 0
        for hits in (policy_hits, regulatory_hits):
            for item in hits[: self.max_per_pool]:
                chunk = item.hit.chunk
                estimated_size = (
                    len(chunk.excerpt_text)
                    + len(chunk.doc_id)
                    + len(chunk.section_path)
                    + len(chunk.clause_id)
                    + 64
                )
                if used_chars + estimated_size > self.max_context_chars:
                    continue
                selected_hits.append(item)
                used_chars += estimated_size

        evidence = [
            EvidenceReference(
                citation_id="",
                chunk_id=item.hit.chunk.chunk_id,
                doc_id=item.hit.chunk.doc_id,
                source_type=item.hit.chunk.source_type,
                section_path=item.hit.chunk.section_path,
                clause_id=item.hit.chunk.clause_id,
                pdf_page_start=item.hit.chunk.pdf_page_start,
                pdf_page_end=item.hit.chunk.pdf_page_end,
                excerpt_hash=item.hit.chunk.excerpt_hash,
            )
            for item in selected_hits
        ]
        aliases = assign_citation_aliases(evidence)
        selected = [
            ContextEvidence(reference=reference, excerpt_text=item.hit.chunk.excerpt_text)
            for reference, item in zip(aliases, selected_hits)
        ]
        rendered_parts = [
            (
                f"[{item.reference.citation_id}] {item.reference.source_type} "
                f"{item.reference.doc_id} {item.reference.section_path} "
                f"clause {item.reference.clause_id} "
                f"PDF page {item.reference.pdf_page_start}-{item.reference.pdf_page_end}\n"
                f"{item.excerpt_text.strip()}"
            )
            for item in selected
        ]
        if not any(item.reference.source_type == "policy" for item in selected):
            raise IncompleteEvidenceError("Context limit excluded all selected-policy evidence.")
        if not any(item.reference.source_type == "regulatory" for item in selected):
            raise IncompleteEvidenceError("Context limit excluded all IRDAI evidence.")
        rendered_context = "\n\n".join(rendered_parts)
        if len(rendered_context) > self.max_context_chars:
            raise IncompleteEvidenceError("Packed context exceeded its configured character limit.")
        return ContextPackage(
            evidence=tuple(selected),
            rendered_context=rendered_context,
        )
