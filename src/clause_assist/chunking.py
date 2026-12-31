from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Iterable, Literal, Mapping

CLAUSE_START = re.compile(
    r"^\s*((?:\d{1,3}\.){1,4}\d{1,3}|(?:[A-Z]{1,5}\d{1,3}))[\).]?\s+\S",
    re.IGNORECASE,
)
SECTION_HEADING = re.compile(
    r"^\s*(?:(?i:chapter|section)\s+[\w.-]+|[A-Z][A-Z0-9 ,&/()'-]{5,})\s*$",
)
EXCEPTION_MARKER = re.compile(
    r"\b(except|exception|unless|subject to|provided that|condition|exclusion)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class PageText:
    pdf_page: int
    text: str
    tables: tuple[str, ...] = ()
    table_html: tuple[str, ...] = ()
    words: tuple[Mapping[str, object], ...] = ()
    characters: tuple[Mapping[str, object], ...] = ()
    layout_elements: tuple[Mapping[str, object], ...] = ()
    layout_category: str = "text"
    cross_check_status: str = "not_checked"
    cross_check_mismatches: tuple[str, ...] = ()
    raw_metadata: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class ChunkCandidate:
    section_path: str
    clause_id: str
    pdf_page_start: int
    pdf_page_end: int
    excerpt_text: str
    chunk_type: str
    parent_bundle_id: str | None = None
    oversized: bool = False


def _lines(pages: Iterable[PageText]) -> list[tuple[int, str]]:
    return [
        (page.pdf_page, line.strip())
        for page in pages
        for line in page.text.splitlines()
        if line.strip()
    ]


def _clause_parts(pages: Iterable[PageText]) -> list[tuple[int, str, str, str]]:
    section = "Unqualified section"
    clause = ""
    rows = []
    for page, line in _lines(pages):
        if SECTION_HEADING.match(line) and len(line) < 140:
            if re.match(r"^(chapter|section)\s+", line, re.IGNORECASE):
                section = line if section == "Unqualified section" else f"{section} > {line}"
            elif len(line.split()) <= 10 and not re.search(r"[.!?;:]$", line):
                section = line
        match = CLAUSE_START.match(line)
        if match:
            clause = match.group(1).rstrip(".")
        rows.append((page, clause, section, line))
    return rows


def clause_boundary_chunks(pages: Iterable[PageText]) -> list[ChunkCandidate]:
    groups: list[list[tuple[int, str, str, str]]] = []
    for row in _clause_parts(pages):
        if CLAUSE_START.match(row[3]) and groups:
            groups.append([])
        if not groups:
            groups.append([])
        groups[-1].append(row)
    return _groups_to_candidates(groups, "clause")


def clause_exception_bundle_chunks(pages: Iterable[PageText]) -> list[ChunkCandidate]:
    groups: list[list[tuple[int, str, str, str]]] = []
    for row in _clause_parts(pages):
        current_line = row[3]
        match = CLAUSE_START.match(current_line)
        if match and groups:
            clause_text = current_line[match.end() :].lower()
            exception_subclause = (
                any(term in clause_text for term in ("exception", "condition", "exclusion"))
                or any(
                    row[1].startswith(existing[1] + ".")
                    for existing in groups[-1]
                    if existing[1]
                )
            )
            if not exception_subclause:
                groups.append([])
        if not groups:
            groups.append([])
        groups[-1].append(row)
    return _groups_to_candidates(groups, "clause_exception_bundle")


def section_window_chunks(pages: Iterable[PageText], window_chars: int = 1200) -> list[ChunkCandidate]:
    result = []
    for page in pages:
        text = page.text.strip()
        for start in range(0, len(text), window_chars):
            part = text[start : start + window_chars]
            clause_matches = list(CLAUSE_START.finditer(part))
            clause_id = clause_matches[-1].group(1).rstrip(".") if clause_matches else ""
            result.append(
                ChunkCandidate(
                    section_path="Unqualified section",
                    clause_id=clause_id,
                    pdf_page_start=page.pdf_page,
                    pdf_page_end=page.pdf_page,
                    excerpt_text=part,
                    chunk_type="section_window",
                )
            )
    return result


def table_aware_rule_chunks(
    pages: Iterable[PageText],
    *,
    max_chars: int = 8192,
) -> list[ChunkCandidate]:
    if max_chars < 1:
        raise ValueError("max_chars must be positive.")
    pages = tuple(pages)
    result: list[ChunkCandidate] = []
    for candidate in clause_exception_bundle_chunks(pages):
        result.extend(_split_oversized_candidate(candidate, max_chars))
    for page in pages:
        for table in page.tables:
            text = table.strip()
            if text:
                parent = "table-" + hashlib.sha256(
                    f"{page.pdf_page}:{text}".encode("utf-8")
                ).hexdigest()[:16]
                result.append(
                    ChunkCandidate(
                        section_path="Unqualified section",
                        clause_id="",
                        pdf_page_start=page.pdf_page,
                        pdf_page_end=page.pdf_page,
                        excerpt_text=text,
                        chunk_type="table_rule",
                        parent_bundle_id=parent,
                        oversized=len(text) > max_chars,
                    )
                )
    return result


def _split_oversized_candidate(
    candidate: ChunkCandidate,
    max_chars: int,
) -> list[ChunkCandidate]:
    if max_chars < 1:
        raise ValueError("max_chars must be positive.")
    if len(candidate.excerpt_text) <= max_chars:
        return [candidate]

    lines = candidate.excerpt_text.splitlines()
    clause_matches = [CLAUSE_START.match(line) for line in lines]
    root_match = next((match for match in clause_matches if match), None)
    if root_match is None:
        return [ChunkCandidate(**{**candidate.__dict__, "oversized": True})]
    root_clause = root_match.group(1).rstrip(".")

    segments: list[list[str]] = []
    for line, match in zip(lines, clause_matches):
        clause_id = match.group(1).rstrip(".") if match else ""
        is_subclause = bool(clause_id.startswith(root_clause + "."))
        if is_subclause and segments:
            segments.append([])
        if not segments:
            segments.append([])
        segments[-1].append(line)

    if len(segments) < 2:
        return [ChunkCandidate(**{**candidate.__dict__, "oversized": True})]

    packed: list[list[str]] = []
    current: list[str] = []
    for segment in segments:
        segment_text = "\n".join(segment).strip()
        if len(segment_text) > max_chars:
            if current:
                packed.append(current)
                current = []
            packed.append(segment)
        elif current and len("\n".join([*current, *segment])) > max_chars:
            packed.append(current)
            current = list(segment)
        else:
            current.extend(segment)
    if current:
        packed.append(current)

    parent_bundle_id = candidate.parent_bundle_id or (
        "bundle-" + hashlib.sha256(candidate.excerpt_text.encode("utf-8")).hexdigest()[:16]
    )
    results = []
    for part in packed:
        text = "\n".join(part).strip()
        part_match = next((CLAUSE_START.match(line) for line in part if CLAUSE_START.match(line)), None)
        results.append(
            ChunkCandidate(
                section_path=candidate.section_path,
                clause_id=part_match.group(1).rstrip(".") if part_match else candidate.clause_id,
                pdf_page_start=candidate.pdf_page_start,
                pdf_page_end=candidate.pdf_page_end,
                excerpt_text=text,
                chunk_type=candidate.chunk_type,
                parent_bundle_id=parent_bundle_id,
                oversized=len(text) > max_chars,
            )
        )
    return results


def _groups_to_candidates(
    groups: list[list[tuple[int, str, str, str]]],
    chunk_type: Literal["clause", "clause_exception_bundle"],
) -> list[ChunkCandidate]:
    results = []
    for group in groups:
        text = "\n".join(row[3] for row in group).strip()
        if not text:
            continue
        page_numbers = [row[0] for row in group]
        clauses = [row[1] for row in group if row[1]]
        if not clauses:
            continue
        section_path = group[-1][2] if group else "Unqualified section"
        results.append(
            ChunkCandidate(
                section_path=section_path,
                clause_id=clauses[-1] if clauses else "",
                pdf_page_start=min(page_numbers),
                pdf_page_end=max(page_numbers),
                excerpt_text=text,
                chunk_type=chunk_type,
                parent_bundle_id=(
                    "bundle-"
                    + hashlib.sha256(
                        (
                            f"{section_path}|{clauses[0] if clauses else ''}|"
                            f"{min(page_numbers)}-{max(page_numbers)}|{text}"
                        ).encode("utf-8")
                    ).hexdigest()[:16]
                ),
            )
        )
    return results


def exception_coverage(chunks: Iterable[ChunkCandidate]) -> tuple[int, int]:
    rows = list(chunks)
    with_marker = sum(bool(EXCEPTION_MARKER.search(chunk.excerpt_text)) for chunk in rows)
    return with_marker, len(rows)
