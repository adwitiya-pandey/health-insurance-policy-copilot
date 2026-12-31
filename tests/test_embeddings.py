from __future__ import annotations

import sys
from types import ModuleType

from clause_assist.embeddings import QwenTextEncoder


def test_qwen_uses_instruction_for_queries_but_not_documents(tmp_path, monkeypatch) -> None:
    calls = {}

    class FakeSentenceTransformer:
        def __init__(self, path, **kwargs):
            calls["init"] = (path, kwargs)

        def get_embedding_dimension(self):
            return 1024

        def encode(self, inputs, **kwargs):
            calls["document"] = kwargs
            return [[0.0] * 1024 for _ in inputs]

        def encode_query(self, inputs, **kwargs):
            assert inputs == "synthetic question"
            calls["query"] = kwargs
            return [0.0] * 1024

    fake_module = ModuleType("sentence_transformers")
    setattr(fake_module, "SentenceTransformer", FakeSentenceTransformer)
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake_module)
    encoder = QwenTextEncoder(
        tmp_path,
        query_instruction="Retrieve relevant policy passages.",
    )

    assert len(encoder.encode_documents(["synthetic policy text"])[0]) == 1024
    assert encoder.encode_query("synthetic question") == [0.0] * 1024
    assert calls["document"]["prompt"] == ""
    assert calls["query"]["prompt"] == (
        "Instruct: Retrieve relevant policy passages.\nQuery: "
    )
