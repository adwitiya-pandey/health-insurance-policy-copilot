from __future__ import annotations

import hashlib
import json
import sys
from contextlib import nullcontext
from types import ModuleType, SimpleNamespace

import pytest

from clause_assist.config import load_config
from clause_assist.infinity_parser import (
    InfinityPageParser,
    InfinityParserOutputError,
    parse_infinity_output,
)


def test_parser_profiles_default_to_pdfplumber_and_define_local_infinity_checkpoint() -> None:
    local = load_config("local_cpu")
    colab = load_config("colab_t4")

    assert local["parser"]["type"] == "pdfplumber"
    assert "CLAUSE_ASSIST_INFINITY_PARSER_DIR" in local["paths"]["infinity_parser"]
    assert colab["parser"]["infinity"]["device"] == "cuda"
    assert colab["parser"]["type"] == "pdfplumber"


def test_infinity_output_preserves_layout_order_and_table_html() -> None:
    raw_output = json.dumps(
        {
            "elements": [
                {
                    "bbox": [10, 20, 900, 100],
                    "category": "title",
                    "text": "<h2>Benefits</h2>",
                },
                {
                    "bbox": [10, 120, 900, 700],
                    "category": "table",
                    "text": "<table><tr><th>Stay</th><td>30 days</td></tr></table>",
                },
            ]
        }
    )

    parsed = parse_infinity_output(raw_output)

    assert [item["reading_order"] for item in parsed.layout_elements] == [0, 1]
    assert parsed.layout_elements[1]["bbox_coordinate_system"] == "normalized_0_1000"
    assert parsed.text == "Benefits"
    assert parsed.tables == ("Stay | 30 days",)
    assert parsed.table_html == (
        "<table><tr><th>Stay</th><td>30 days</td></tr></table>",
    )
    assert parsed.raw_output == raw_output


def test_infinity_output_accepts_documented_layout_array_shape() -> None:
    parsed = parse_infinity_output(
        json.dumps(
            [
                {
                    "bbox": [0, 0, 1000, 1000],
                    "category": "text",
                    "text": "<p>Example wording</p>",
                }
            ]
        )
    )

    assert parsed.text == "Example wording"
    assert parsed.layout_elements[0]["reading_order"] == 0


def test_infinity_adapter_uses_local_transformers_checkpoint_and_generates_once(
    tmp_path,
    monkeypatch,
) -> None:
    checkpoint = tmp_path / "checkpoint"
    checkpoint.mkdir()
    weights = checkpoint / "model.safetensors"
    weights.write_bytes(b"synthetic-checkpoint")
    expected_hash = hashlib.sha256(weights.read_bytes()).hexdigest()
    calls = []

    class FakeTokens:
        shape = (1, 3)

        def __getitem__(self, key):
            del key
            return self

    class FakeInputs(dict):
        def to(self, device):
            calls.append(("inputs.to", device))
            return self

    class FakeProcessor:
        tokenizer = SimpleNamespace(eos_token_id=1, pad_token_id=0)

        @classmethod
        def from_pretrained(cls, path, **kwargs):
            calls.append(("processor.load", path, kwargs))
            return cls()

        def apply_chat_template(self, messages, **kwargs):
            calls.append(("chat_template", messages, kwargs))
            return "synthetic prompt"

        def __call__(self, **kwargs):
            calls.append(("processor.call", kwargs))
            return FakeInputs(input_ids=FakeTokens())

        def batch_decode(self, token_ids, **kwargs):
            calls.append(("decode", token_ids, kwargs))
            return [
                json.dumps(
                    {
                        "elements": [
                            {
                                "bbox": [10, 20, 900, 200],
                                "category": "text",
                                "text": "Synthetic wording",
                            }
                        ]
                    }
                )
            ]

    class FakeModel:
        @classmethod
        def from_pretrained(cls, path, **kwargs):
            calls.append(("model.load", path, kwargs))
            return cls()

        def to(self, device):
            calls.append(("model.to", device))
            return self

        def eval(self):
            return self

        def generate(self, **kwargs):
            calls.append(("generate", kwargs))
            return FakeTokens()

    fake_torch = ModuleType("torch")
    setattr(fake_torch, "cuda", SimpleNamespace(is_available=lambda: False))
    setattr(fake_torch, "inference_mode", nullcontext)
    fake_psutil = ModuleType("psutil")
    setattr(fake_psutil, "virtual_memory", lambda: SimpleNamespace(available=10**9))
    fake_qwen_utils = ModuleType("qwen_vl_utils")

    def fake_process_vision_info(_messages, *, image_patch_size):
        del _messages
        calls.append(("vision", image_patch_size))
        return [object()], None, None

    setattr(fake_qwen_utils, "process_vision_info", fake_process_vision_info)
    fake_transformers = ModuleType("transformers")
    setattr(fake_transformers, "AutoModelForImageTextToText", FakeModel)
    setattr(fake_transformers, "AutoProcessor", FakeProcessor)
    def fake_version(_package):
        del _package
        return "synthetic-transformers"

    monkeypatch.setitem(sys.modules, "torch", fake_torch)
    monkeypatch.setitem(sys.modules, "psutil", fake_psutil)
    monkeypatch.setitem(sys.modules, "qwen_vl_utils", fake_qwen_utils)
    monkeypatch.setitem(sys.modules, "transformers", fake_transformers)
    monkeypatch.setattr(
        "clause_assist.infinity_parser.importlib.metadata.version",
        fake_version,
    )

    parser = InfinityPageParser(
        model_path=checkpoint,
        model_revision="synthetic-revision",
        weights_file="model.safetensors",
        expected_weights_sha256=expected_hash,
        device="cpu",
    )
    parsed = parser.parse_page(object())

    assert parsed.text == "Synthetic wording"
    assert [call[0] for call in calls].count("generate") == 1
    assert next(call for call in calls if call[0] == "model.load")[2]["local_files_only"] is True
    assert next(call for call in calls if call[0] == "vision")[1] == 16
    parser.close()


@pytest.mark.parametrize(
    "element",
    [
        {"bbox": [0, 0, 1200, 900], "category": "text", "text": "invalid bbox"},
        {"bbox": [0, 0, 900, 900], "category": "unknown", "text": "invalid category"},
        {"bbox": [900, 0, 100, 900], "category": "text", "text": "reversed bbox"},
    ],
)
def test_infinity_output_rejects_invalid_layout_metadata(element) -> None:
    with pytest.raises(InfinityParserOutputError):
        parse_infinity_output(json.dumps({"elements": [element]}))
