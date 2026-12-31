from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, Literal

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


@dataclass(frozen=True)
class ChunkCandidate:
    section_path: str
    clause_id: str
    pdf_page_start: int
    pdf_page_end: int
    excerpt_text: str
    chunk_type: str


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


def table_aware_rule_chunks(pages: Iterable[PageText]) -> list[ChunkCandidate]:
    pages = tuple(pages)
    result = clause_exception_bundle_chunks(pages)
    for page in pages:
        for table in page.tables:
            text = table.strip()
            if text:
                result.append(
                    ChunkCandidate(
                        section_path="Unqualified section",
                        clause_id="",
                        pdf_page_start=page.pdf_page,
                        pdf_page_end=page.pdf_page,
                        excerpt_text=text,
                        chunk_type="table_rule",
                    )
                )
    return result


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
        section_path = group[-1][2] if group else "Unqualified section"
        results.append(
            ChunkCandidate(
                section_path=section_path,
                clause_id=clauses[-1] if clauses else "",
                pdf_page_start=min(page_numbers),
                pdf_page_end=max(page_numbers),
                excerpt_text=text,
                chunk_type=chunk_type,
            )
        )
    return results


def exception_coverage(chunks: Iterable[ChunkCandidate]) -> tuple[int, int]:
    rows = list(chunks)
    with_marker = sum(bool(EXCEPTION_MARKER.search(chunk.excerpt_text)) for chunk in rows)
    return with_marker, len(rows)
