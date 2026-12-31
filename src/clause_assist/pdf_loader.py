from __future__ import annotations

import html
import importlib.metadata
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

import pdfplumber
from pypdf import PdfReader

from clause_assist.chunking import PageText
from clause_assist.contracts import CorpusDocument
from clause_assist.infinity_parser import ParsedPage
from clause_assist.integrity import sha256_file

EXTRACTION_SETTINGS_VERSION = "pdfplumber-text-tables-v1"
INFINITY_RENDER_SETTINGS_VERSION = "pdfium-page-render-v1"
CLAUSE_TOKEN = re.compile(r"\b(?:[A-Z]{1,5}\d{1,3}|\d{1,3}(?:\.\d{1,4}){1,4})\b", re.I)
NUMBER_TOKEN = re.compile(
    r"\b\d[\d,]*(?:\.\d+)?\s*(?:%|percent|days?|months?|years?)?\b",
    re.I,
)
DATE_TOKEN = re.compile(
    r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|"
    r"\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{4})\b",
    re.I,
)
DEFINED_TERM_PATTERNS = (
    re.compile(r'"([^"\n]{2,100})"'),
    re.compile(r"“([^”\n]{2,100})”"),
    re.compile(r"‘([^’\n]{2,100})’"),
)


class PdfIdentityMismatchError(ValueError):
    pass


@dataclass(frozen=True)
class PdfExtraction:
    doc_id: str
    filename: str
    source_type: str
    sha256: str
    page_count: int
    parser: str
    parser_version: str
    extraction_settings_version: str
    model_revision: str | None
    prompt_version: str | None
    pages: tuple[PageText, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "filename": self.filename,
            "source_type": self.source_type,
            "sha256": self.sha256,
            "page_count": self.page_count,
            "parser": self.parser,
            "parser_version": self.parser_version,
            "extraction_settings_version": self.extraction_settings_version,
            "model_revision": self.model_revision,
            "prompt_version": self.prompt_version,
            "pages": [asdict(page) for page in self.pages],
        }


class PageImageParser(Protocol):
    model_revision: str
    prompt_version: str
    transformers_version: str
    weights_sha256: str

    def parse_page(self, image: Any) -> ParsedPage: ...


ParserType = Literal["pdfplumber", "infinity"]


def _key_tokens(text: str) -> set[str]:
    matches = set()
    for pattern in (CLAUSE_TOKEN, DATE_TOKEN, NUMBER_TOKEN):
        matches.update(" ".join(match.group(0).casefold().split()) for match in pattern.finditer(text))
    for pattern in DEFINED_TERM_PATTERNS:
        matches.update(" ".join(match.group(1).casefold().split()) for match in pattern.finditer(text))
    return matches


def _table_html(rows: list[list[str | None]]) -> str:
    rendered_rows = []
    for row in rows:
        cells = "".join(f"<td>{html.escape(cell or '')}</td>" for cell in row)
        rendered_rows.append(f"<tr>{cells}</tr>")
    return "<table>" + "".join(rendered_rows) + "</table>"


def _table_text(rows: list[list[str | None]]) -> str:
    return "\n".join(" | ".join((cell or "").strip() for cell in row) for row in rows).strip()


def _word_box(word: dict[str, Any]) -> dict[str, object]:
    keys = ("text", "x0", "x1", "top", "bottom", "doctop", "direction")
    return {key: word[key] for key in keys if key in word}


def _character_box(character: dict[str, Any]) -> dict[str, object]:
    keys = ("text", "x0", "x1", "top", "bottom", "doctop", "fontname", "size")
    return {key: character[key] for key in keys if key in character}


def _cross_check(
    extracted_text: str,
    pypdf_text: str,
    *,
    parser_name: str,
) -> tuple[str, tuple[str, ...]]:
    if not extracted_text.strip():
        return (
            "no_text_layer" if not pypdf_text.strip() else "mismatch",
            (f"{parser_name}_no_text",) if pypdf_text.strip() else (),
        )
    if not pypdf_text.strip():
        return "no_text_layer", ("pypdf_no_text",)
    missing_tokens = sorted(_key_tokens(extracted_text) - _key_tokens(pypdf_text))
    return ("pass", ()) if not missing_tokens else ("mismatch", tuple(missing_tokens))


def _extract_pdfplumber_pages(
    path: Path,
    reader: PdfReader,
    document: CorpusDocument,
) -> tuple[PageText, ...]:
    with pdfplumber.open(path) as pdf:
        if len(reader.pages) != len(pdf.pages):
            raise ValueError(f"{document.doc_id}: pdfplumber and pypdf page counts differ.")

        pages = []
        for index, page in enumerate(pdf.pages):
            text = page.extract_text() or ""
            word_boxes = tuple(_word_box(word) for word in page.extract_words())
            character_boxes = tuple(_character_box(character) for character in page.chars)
            table_texts = []
            table_html = []
            for table in page.find_tables():
                rows = table.extract() or []
                if rows:
                    table_texts.append(_table_text(rows))
                    table_html.append(_table_html(rows))

            pypdf_text = reader.pages[index].extract_text() or ""
            extracted_text = "\n".join([text, *table_texts])
            status, mismatches = _cross_check(
                extracted_text,
                pypdf_text,
                parser_name="pdfplumber",
            )
            pages.append(
                PageText(
                    pdf_page=index + 1,
                    text=text,
                    tables=tuple(table_texts),
                    table_html=tuple(table_html),
                    words=word_boxes,
                    characters=character_boxes,
                    layout_category=(
                        "text_and_tables"
                        if text.strip() and table_texts
                        else "tables"
                        if table_texts
                        else "text"
                        if text.strip()
                        else "empty"
                    ),
                    cross_check_status=status,
                    cross_check_mismatches=mismatches,
                    raw_metadata={
                        "page_width": page.width,
                        "page_height": page.height,
                        "word_count": len(word_boxes),
                        "character_count": len(character_boxes),
                        "table_count": len(table_texts),
                    },
                )
            )
    return tuple(pages)


def _extract_infinity_pages(
    path: Path,
    reader: PdfReader,
    document: CorpusDocument,
    parser: PageImageParser,
    *,
    render_scale: int,
) -> tuple[PageText, ...]:
    if render_scale <= 0:
        raise ValueError("render_scale must be positive.")
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(str(path))
    try:
        if len(reader.pages) != len(pdf):
            raise ValueError(f"{document.doc_id}: pypdfium2 and pypdf page counts differ.")
        pages = []
        for index in range(len(pdf)):
            pdf_page = pdf[index]
            try:
                bitmap = pdf_page.render(scale=render_scale)
                try:
                    rendered_image = bitmap.to_pil()
                    try:
                        rgb_image = rendered_image.convert("RGB")
                        try:
                            parsed = parser.parse_page(rgb_image)
                            image_width, image_height = rgb_image.size
                        finally:
                            rgb_image.close()
                    finally:
                        rendered_image.close()
                finally:
                    bitmap.close()
            finally:
                pdf_page.close()

            pypdf_text = reader.pages[index].extract_text() or ""
            extracted_text = "\n".join([parsed.text, *parsed.tables])
            status, mismatches = _cross_check(
                extracted_text,
                pypdf_text,
                parser_name="infinity_parser",
            )
            pages.append(
                PageText(
                    pdf_page=index + 1,
                    text=parsed.text,
                    tables=parsed.tables,
                    table_html=parsed.table_html,
                    layout_category="infinity_parser3_preview",
                    cross_check_status=status,
                    cross_check_mismatches=mismatches,
                    layout_elements=parsed.layout_elements,
                    raw_metadata={
                        "image_width": image_width,
                        "image_height": image_height,
                        "bbox_coordinate_system": "normalized_0_1000",
                        "reading_order": [item["reading_order"] for item in parsed.layout_elements],
                        "raw_parser_output": parsed.raw_output,
                        "raw_parser_json": parsed.raw_json,
                        "model_revision": parser.model_revision,
                        "prompt_version": parser.prompt_version,
                        "weights_sha256": parser.weights_sha256,
                        "transformers_version": parser.transformers_version,
                        "render_scale": render_scale,
                    },
                )
            )
        return tuple(pages)
    finally:
        pdf.close()


def extract_pdf(
    path: Path,
    document: CorpusDocument,
    *,
    parser_type: ParserType = "pdfplumber",
    page_image_parser: PageImageParser | None = None,
    infinity_render_scale: int = 2,
) -> PdfExtraction:
    if not path.is_file():
        raise FileNotFoundError(path)
    if parser_type not in {"pdfplumber", "infinity"}:
        raise ValueError(f"Unsupported PDF parser type: {parser_type}")
    actual_sha256 = sha256_file(path)
    if actual_sha256 != document.sha256:
        raise PdfIdentityMismatchError(
            f"{document.doc_id}: PDF SHA-256 does not match the manifest."
        )

    reader = PdfReader(str(path), strict=False)
    model_revision = None
    prompt_version = None
    if parser_type == "pdfplumber":
        pages = _extract_pdfplumber_pages(path, reader, document)
        parser_version = importlib.metadata.version("pdfplumber")
        settings_version = EXTRACTION_SETTINGS_VERSION
    else:
        if page_image_parser is None:
            raise ValueError("parser_type='infinity' requires an Infinity page parser instance.")
        pages = _extract_infinity_pages(
            path,
            reader,
            document,
            page_image_parser,
            render_scale=infinity_render_scale,
        )
        parser_version = (
            f"transformers-{page_image_parser.transformers_version};"
            f"model={page_image_parser.model_revision};"
            f"weights={page_image_parser.weights_sha256};"
            f"prompt={page_image_parser.prompt_version}"
        )
        model_revision = page_image_parser.model_revision
        prompt_version = page_image_parser.prompt_version
        settings_version = INFINITY_RENDER_SETTINGS_VERSION
    return PdfExtraction(
        doc_id=document.doc_id,
        filename=document.filename,
        source_type=document.source_type,
        sha256=actual_sha256,
        page_count=len(pages),
        parser=parser_type,
        parser_version=parser_version,
        extraction_settings_version=settings_version,
        model_revision=model_revision,
        prompt_version=prompt_version,
        pages=pages,
    )
