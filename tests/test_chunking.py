from clause_assist.chunking import (
    PageText,
    clause_boundary_chunks,
    clause_exception_bundle_chunks,
    section_window_chunks,
    table_aware_rule_chunks,
)


def test_clause_exception_bundle_keeps_exception_with_governing_clause() -> None:
    pages = [
        PageText(
            7,
            "1.1 Hospitalisation\nThe benefit is payable.\n"
            "1.1.1 Exception: unless excluded.\n"
            "1.2 Waiting period\nA period applies.",
        )
    ]
    boundary = clause_boundary_chunks(pages)
    bundled = clause_exception_bundle_chunks(pages)

    assert len(boundary) == 3
    assert len(bundled) == 2
    assert "1.1.1 Exception: unless excluded." in bundled[0].excerpt_text
    assert bundled[0].pdf_page_start == 7


def test_section_window_and_table_chunks_keep_page_provenance() -> None:
    pages = [PageText(11, "1.1 Benefits\n" + ("Long text. " * 150), ("Header | Row | Unit",))]

    windows = section_window_chunks(pages, window_chars=200)
    table_chunks = table_aware_rule_chunks(pages)

    assert len(windows) > 1
    assert all(chunk.pdf_page_start == chunk.pdf_page_end == 11 for chunk in windows)
    assert any(chunk.chunk_type == "table_rule" and chunk.pdf_page_start == 11 for chunk in table_chunks)


def test_oversized_bundle_splits_only_at_subclause_boundaries() -> None:
    page = PageText(
        3,
        "BENEFITS\n"
        "1.1 Hospitalisation\n"
        "Introductory benefit text.\n"
        "1.1.1 First rule\n"
        + ("first rule detail " * 16)
        + "\n1.1.2 Second rule\n"
        + ("second rule detail " * 16),
    )

    chunks = table_aware_rule_chunks([page], max_chars=360)

    assert len(chunks) > 1
    assert all(len(chunk.excerpt_text) <= 360 for chunk in chunks)
    assert len({chunk.parent_bundle_id for chunk in chunks}) == 1
    assert any("1.1.1 First rule" in chunk.excerpt_text for chunk in chunks)
    assert any("1.1.2 Second rule" in chunk.excerpt_text for chunk in chunks)
    assert chunks[0].clause_id == "1.1"
