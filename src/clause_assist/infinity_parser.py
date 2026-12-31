from __future__ import annotations

import gc
import importlib.metadata
import json
import math
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Protocol, cast

from clause_assist.integrity import sha256_file

INFINITY_PROMPT_VERSION = "infinity-parser3-page-json-v1"
INFINITY_CATEGORIES = {
    "header",
    "title",
    "text",
    "figure",
    "table",
    "formula",
    "figure_caption",
    "table_caption",
    "formula_caption",
    "figure_footnote",
    "table_footnote",
    "page_footnote",
    "footer",
}
INFINITY_PAGE_PROMPT = """Parse this single rendered PDF page. Return only a JSON object with an
"elements" array. Each array item must contain "bbox", "category", and "text".
"bbox" is [x1, y1, x2, y2] with coordinates normalized from 0 to 1000.
"category" must be one of: header, title, text, figure, table, formula,
figure_caption, table_caption, formula_caption, figure_footnote,
table_footnote, page_footnote, footer.
Keep elements in human reading order. Preserve visible wording without adding
inferred content. Use HTML text for layout fragments and HTML tables for tables.
Use an empty text value for figures without text. Do not include markdown fences."""

_FENCED_JSON = re.compile(r"\A```(?:json)?\s*(.*?)\s*```\Z", re.IGNORECASE | re.DOTALL)


class InfinityParserOutputError(ValueError):
    pass


class _TokenOutput(Protocol):
    @property
    def shape(self) -> tuple[int, ...]: ...

    def __getitem__(self, key: tuple[slice, slice]) -> _TokenOutput: ...


class _InfinityModel(Protocol):
    def to(self, device: str) -> _InfinityModel: ...

    def eval(self) -> _InfinityModel: ...

    def generate(self, **kwargs: Any) -> _TokenOutput: ...


@dataclass(frozen=True)
class ParsedPage:
    raw_output: str
    raw_json: object
    layout_elements: tuple[dict[str, object], ...]
    text: str
    tables: tuple[str, ...]
    table_html: tuple[str, ...]


class _HTMLFragmentText(HTMLParser):
    _BLOCK_TAGS = {
        "br",
        "caption",
        "dd",
        "div",
        "dl",
        "dt",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "li",
        "ol",
        "p",
        "pre",
        "table",
        "tbody",
        "tfoot",
        "thead",
        "tr",
        "ul",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del attrs
        if tag in self._BLOCK_TAGS and tag not in {"td", "th"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"td", "th"}:
            self.parts.append(" | ")
        elif tag in self._BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def _fragment_text(value: str) -> str:
    parser = _HTMLFragmentText()
    parser.feed(value)
    parser.close()
    lines = [
        " ".join(line.split()).strip(" |")
        for line in "".join(parser.parts).splitlines()
    ]
    return "\n".join(line for line in lines if line).strip()


def _validated_elements(payload: object) -> tuple[dict[str, object], ...]:
    if isinstance(payload, list):
        source_elements = payload
    elif isinstance(payload, dict) and isinstance(payload.get("elements"), list):
        source_elements = payload["elements"]
    else:
        raise InfinityParserOutputError(
            "Infinity Parser output must be a layout array or an object with an elements array."
        )

    elements: list[dict[str, object]] = []
    for order, value in enumerate(source_elements):
        if not isinstance(value, dict):
            raise InfinityParserOutputError(f"Element {order} must be a JSON object.")
        bbox = value.get("bbox")
        category = value.get("category")
        text = value.get("text")
        if (
            not isinstance(bbox, list)
            or len(bbox) != 4
            or any(
                isinstance(coordinate, bool)
                or not isinstance(coordinate, (int, float))
                or coordinate < 0
                or coordinate > 1000
                or not math.isfinite(coordinate)
                for coordinate in bbox
            )
        ):
            raise InfinityParserOutputError(
                f"Element {order} has an invalid normalized bounding box."
            )
        if bbox[0] > bbox[2] or bbox[1] > bbox[3]:
            raise InfinityParserOutputError(
                f"Element {order} has reversed bounding-box coordinates."
            )
        if not isinstance(category, str) or category not in INFINITY_CATEGORIES:
            raise InfinityParserOutputError(f"Element {order} has an unsupported category.")
        if not isinstance(text, str):
            raise InfinityParserOutputError(f"Element {order} text must be a string.")
        elements.append(
            {
                "reading_order": order,
                "bbox": list(bbox),
                "bbox_coordinate_system": "normalized_0_1000",
                "category": category,
                "text": text,
            }
        )
    return tuple(elements)


def parse_infinity_output(raw_output: str) -> ParsedPage:
    candidate = raw_output.strip()
    fenced_match = _FENCED_JSON.fullmatch(candidate)
    if fenced_match:
        candidate = fenced_match.group(1).strip()
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError as error:
        raise InfinityParserOutputError("Infinity Parser returned invalid JSON.") from error

    elements = _validated_elements(payload)
    page_text: list[str] = []
    tables: list[str] = []
    table_html: list[str] = []
    for element in elements:
        category = element["category"]
        fragment = element["text"]
        if not isinstance(category, str) or not isinstance(fragment, str):
            raise InfinityParserOutputError("Validated layout element has invalid field types.")
        plain_text = _fragment_text(fragment)
        if category == "table":
            if plain_text:
                tables.append(plain_text)
            if fragment.strip():
                table_html.append(fragment)
        elif category != "figure" and plain_text:
            page_text.append(plain_text)

    return ParsedPage(
        raw_output=raw_output,
        raw_json=payload,
        layout_elements=elements,
        text="\n".join(page_text),
        tables=tuple(tables),
        table_html=tuple(table_html),
    )


class InfinityPageParser:
    def __init__(
        self,
        *,
        model_path: Path,
        model_revision: str,
        weights_file: str,
        expected_weights_sha256: str,
        device: str,
        dtype: str = "auto",
        max_new_tokens: int = 32768,
        min_pixels: int = 2048,
        max_pixels: int = 4096 * 4096,
        prompt_version: str = INFINITY_PROMPT_VERSION,
    ) -> None:
        if not model_path.is_dir():
            raise FileNotFoundError(f"Infinity Parser checkpoint directory not found: {model_path}")
        if max_new_tokens < 1:
            raise ValueError("max_new_tokens must be positive.")
        if min_pixels < 1 or max_pixels < min_pixels:
            raise ValueError("Infinity Parser pixel limits are invalid.")
        weights_path = model_path / weights_file
        if not weights_path.is_file():
            raise FileNotFoundError(f"Infinity Parser weights not found: {weights_path}")

        import psutil
        weight_bytes = weights_path.stat().st_size
        available_bytes = psutil.virtual_memory().available
        if available_bytes < weight_bytes:
            raise MemoryError(
                "Available system memory is below the Infinity Parser checkpoint weight size; "
                "model loading was not attempted."
            )
        actual_weights_sha256 = sha256_file(weights_path)
        if actual_weights_sha256 != expected_weights_sha256:
            raise ValueError("Infinity Parser checkpoint SHA-256 does not match the configured value.")

        import torch
        from qwen_vl_utils import process_vision_info
        from transformers import AutoModelForImageTextToText, AutoProcessor

        if device.startswith("cuda") and not torch.cuda.is_available():
            raise RuntimeError(f"Configured Infinity Parser device is unavailable: {device}")

        self.model_revision = model_revision
        self.prompt_version = prompt_version
        self.weights_sha256 = actual_weights_sha256
        self.transformers_version = importlib.metadata.version("transformers")
        self._torch = torch
        self._process_vision_info = process_vision_info
        self._device = device
        self._min_pixels = min_pixels
        self._max_pixels = max_pixels
        self._max_new_tokens = max_new_tokens
        if dtype == "auto":
            model_dtype: Any = "auto"
        elif dtype in {"float16", "bfloat16", "float32"}:
            model_dtype = getattr(torch, dtype)
        else:
            raise ValueError(f"Unsupported Infinity Parser dtype: {dtype}")
        self._processor = AutoProcessor.from_pretrained(
            str(model_path),
            local_files_only=True,
        )
        self._model = cast(
            _InfinityModel,
            AutoModelForImageTextToText.from_pretrained(
                str(model_path),
                dtype=model_dtype,
                local_files_only=True,
            ),
        ).to(device)
        self._model.eval()

    def parse_page(self, image: Any) -> ParsedPage:
        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "image": image,
                        "min_pixels": self._min_pixels,
                        "max_pixels": self._max_pixels,
                    },
                    {"type": "text", "text": INFINITY_PAGE_PROMPT},
                ],
            }
        ]
        prompt = self._processor.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,
        )
        image_inputs, _, _ = self._process_vision_info(messages, image_patch_size=16)
        if not image_inputs:
            raise RuntimeError("Infinity Parser did not receive a rendered page image.")
        inputs = self._processor(
            text=prompt,
            images=image_inputs,
            do_resize=False,
            padding=True,
            return_tensors="pt",
        ).to(self._device)
        with self._torch.inference_mode():
            generated = self._model.generate(
                **inputs,
                max_new_tokens=self._max_new_tokens,
                do_sample=False,
                eos_token_id=self._processor.tokenizer.eos_token_id,
                pad_token_id=self._processor.tokenizer.pad_token_id,
            )
        generated_ids = generated[:, inputs["input_ids"].shape[1] :]
        output = self._processor.batch_decode(
            generated_ids,
            skip_special_tokens=True,
            clean_up_tokenization_spaces=False,
        )[0]
        return parse_infinity_output(output)

    def close(self) -> None:
        del self._model
        del self._processor
        gc.collect()
        if self._device.startswith("cuda"):
            self._torch.cuda.empty_cache()
