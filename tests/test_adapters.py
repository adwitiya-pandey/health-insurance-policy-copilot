from pathlib import Path
from types import SimpleNamespace

import pytest
import clause_assist.adapters as adapters

from clause_assist.adapters import (
    EMBEDDING_PROFILES,
    RERANKER_PROFILES,
    GENERATOR_PROFILES,
    PgVectorStore,
    RerankerAdapter,
    EmbeddingAdapter,
    augment_evidence,
    create_chunker,
    create_generator,
    create_parser,
    create_vector_store,
    hybrid_retrieve,
)


def test_embedding_profiles_and_mock_encoding():
    assert len(EMBEDDING_PROFILES) == 6
    for name, profile in EMBEDDING_PROFILES.items():
        vectors = EmbeddingAdapter(name).encode(["policy clause"], query=True, batch_size=2)
        assert len(vectors) == 1
        assert len(vectors[0]) == profile["dimension"]


def test_reranker_profiles_and_none_passthrough():
    assert len(RERANKER_PROFILES) == 4
    candidates = [{"chunk_id": "P1", "dense_score": 0.8}, {"chunk_id": "P2", "dense_score": 0.6}]
    for name in RERANKER_PROFILES:
        ranked = RerankerAdapter(name).rerank("query", candidates, top_n=1)
        assert len(ranked) == 1
        assert "rerank_score" in ranked[0]


def test_chunker_parameters_change_output():
    text = "Clause 3.1 means benefits apply.\n\nException: emergencies are excluded."
    small = create_chunker("fixed_window").chunk(text, {"max_chars": 20, "overlap": 0, "minimum_chunk_size": 5})
    large = create_chunker("hybrid").chunk(text, {"max_chars": 200, "overlap": 0, "minimum_chunk_size": 5})
    assert len(small) > len(large)
    assert large[0]["parent_bundle_id"]


def test_vector_adapters_and_pgvector_sql():
    documents = [
        {"chunk_id": "P1", "doc_id": "policy:a", "text": "a"},
        {"chunk_id": "P2", "doc_id": "policy:b", "text": "b"},
    ]
    vectors = [[1.0, 0.0], [0.0, 1.0]]
    for name in ("numpy_exact", "faiss_flat", "faiss_hnsw", "faiss_ivf", "chroma", "lancedb", "pgvector_hnsw", "pgvector_ivfflat"):
        store = create_vector_store(name)
        store.upsert(documents, vectors, {"namespace": name})
        results = store.search([1.0, 0.0], {"doc_id": "policy:a", "top_k": 5})
        assert results[0]["chunk_id"] == "P1"
    assert "CREATE TABLE" in PgVectorStore.table_sql()
    assert "hnsw" in PgVectorStore.index_sql(mode="hnsw")
    assert "ivfflat" in PgVectorStore.index_sql(mode="ivfflat")


def test_retrieval_modes_and_stable_aliases():
    dense = [{"chunk_id": "P1", "dense_score": 0.9, "source_type": "policy"}]
    sparse = [{"chunk_id": "P2", "sparse_score": 0.8, "source_type": "policy"}]
    assert len(hybrid_retrieve(dense, sparse, "dense_only", {"final_top_k": 1})) == 1
    assert len(hybrid_retrieve(dense, sparse, "sparse_only", {"final_top_k": 1})) == 1
    rrf = hybrid_retrieve(dense, sparse, "hybrid_rrf", {"rrf_k": 60, "final_top_k": 2})
    weighted = hybrid_retrieve(dense, sparse, "hybrid_weighted", {"dense_weight": 0.9, "sparse_weight": 0.1, "final_top_k": 2})
    assert rrf and weighted
    policy = [{"chunk_id": "P1", "source_type": "policy", "rank": 1}]
    irdai = [{"chunk_id": "R1", "source_type": "irdai", "rank": 1}]
    packed = augment_evidence(policy, irdai, "policy_first", {})
    assert [item["alias"] for item in packed] == ["P1", "R1"]


def test_generator_profiles_and_mock_dispatch():
    assert len(GENERATOR_PROFILES) == 5
    for name in ("evidence_only", "mock", "exact_sompoa_gguf", "stock_qwen35_gguf", "smaller_qwen_gguf"):
        generator = create_generator(name)
        if hasattr(generator, "generate"):
            result = generator.generate("prompt", {"mock": True}) if name in {"exact_sompoa_gguf", "stock_qwen35_gguf", "smaller_qwen_gguf"} else generator.generate("prompt", {})
            assert "state" in result


def test_llama_command_uses_profile_settings_and_parses_structured_output(tmp_path, monkeypatch):
    model = tmp_path / "model.gguf"
    cli = tmp_path / "llama-cli.exe"
    model.write_bytes(b"synthetic model fixture")
    cli.write_bytes(b"synthetic executable fixture")
    monkeypatch.setattr(adapters._lazy("psutil"), "virtual_memory", lambda: SimpleNamespace(available=8 * 1024**3))
    calls = {}

    def fake_run(command, **kwargs):
        calls["command"] = command
        calls["kwargs"] = kwargs
        return SimpleNamespace(stdout='diagnostics\\n{"answer":"Position","conditions":[],"exceptions":[],"citations":["P1"]}')

    monkeypatch.setattr(adapters.subprocess, "run", fake_run)
    monkeypatch.setenv("CLAUSE_ASSIST_LLAMA_CLI", str(cli))
    monkeypatch.setenv("CLAUSE_ASSIST_GGUF_PATH", str(model))
    result = adapters.create_generator("exact_sompoa_gguf").generate("synthetic prompt", {
        "context_size": 4096,
        "temperature": 0.1,
        "top_p": 0.9,
        "max_tokens": 128,
        "threads": 2,
        "kv_cache_type": "f16",
    })
    command = calls["command"]
    assert result["answer"] == "Position"
    assert str(model) in command
    assert "--ctx-size" in command and "4096" in command
    assert "--json-schema-file" in command
    assert "--cache-type-k" in command
    assert calls["kwargs"]["stdin"] is adapters.subprocess.DEVNULL
    assert calls["kwargs"]["timeout"] == 240


def test_llama_generator_rejects_insufficient_memory(tmp_path, monkeypatch):
    model = tmp_path / "model.gguf"
    model.write_bytes(b"x" * 100)
    cli = tmp_path / "llama-cli.exe"
    cli.write_bytes(b"x")
    monkeypatch.setattr(adapters._lazy("psutil"), "virtual_memory", lambda: SimpleNamespace(available=1))
    monkeypatch.setenv("CLAUSE_ASSIST_LLAMA_CLI", str(cli))
    monkeypatch.setenv("CLAUSE_ASSIST_GGUF_PATH", str(model))
    with pytest.raises(adapters.AdapterError, match="Insufficient available memory"):
        adapters.create_generator("exact_sompoa_gguf").generate("prompt", {})


def test_mock_parsers_dispatch(tmp_path: Path):
    pdf = tmp_path / "synthetic.pdf"
    from pypdf import PdfWriter
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    with pdf.open("wb") as stream:
        writer.write(stream)
    for name in ("pdfplumber_thin_border", "pdfplumber_default", "pypdf", "pypdfium2", "pymupdf", "docling", "infinity"):
        parser = create_parser(name)
        if name in {"docling", "infinity"}:
            result = parser.parse(pdf, {"mock": True})
        else:
            try:
                result = parser.parse(pdf, {})
            except Exception as exc:
                pytest.fail(f"{name} dispatch raised unexpected real-parser error: {exc}")
        assert "pages" in result
