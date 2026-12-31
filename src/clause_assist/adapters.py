from __future__ import annotations

import hashlib
import importlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence


class AdapterError(RuntimeError):
    pass


class GeneratorNotReadyError(AdapterError):
    pass


class GenerationFailedError(AdapterError):
    pass


def _lazy(name: str):
    try:
        return importlib.import_module(name)
    except ImportError as exc:
        raise AdapterError(f"Missing optional dependency '{name}'.") from exc


EMBEDDING_PROFILES = {
    "Qwen/Qwen3-Embedding-0.6B": {"model_id": "Qwen/Qwen3-Embedding-0.6B", "revision": "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3", "dimension": 1024, "query_prefix": "Given a health insurance policy clause-assistance question, retrieve relevant passages that answer the question.", "document_prefix": "", "normalize": True, "max_length": 32768, "dtype": "float32"},
    "BAAI/bge-m3": {"model_id": "BAAI/bge-m3", "revision": None, "dimension": 1024, "query_prefix": "Represent this health-insurance clause question for retrieval:", "document_prefix": "", "normalize": True, "max_length": 8192, "dtype": "float32"},
    "harrier-oss-v1-0.6b": {"model_id": "harrier-oss-v1-0.6b", "revision": None, "dimension": 768, "query_prefix": "", "document_prefix": "", "normalize": True, "max_length": 512, "dtype": "float32"},
    "nomic-embed-text-v1.5": {"model_id": "nomic-ai/nomic-embed-text-v1.5", "revision": None, "dimension": 768, "query_prefix": "search_query:", "document_prefix": "search_document:", "normalize": True, "max_length": 8192, "dtype": "float32"},
    "snowflake-arctic-embed-m-v1.5": {"model_id": "Snowflake/snowflake-arctic-embed-m-v1.5", "revision": None, "dimension": 768, "query_prefix": "Represent this sentence for searching relevant passages:", "document_prefix": "", "normalize": True, "max_length": 512, "dtype": "float32"},
    "BAAI/bge-small-en-v1.5": {"model_id": "BAAI/bge-small-en-v1.5", "revision": None, "dimension": 384, "query_prefix": "Represent this sentence for searching relevant passages:", "document_prefix": "", "normalize": True, "max_length": 512, "dtype": "float32"},
}

RERANKER_PROFILES = {
    "none": {"model_id": None, "revision": None, "batch_size": 1, "max_length": 512, "dtype": "float32"},
    "BAAI/bge-reranker-v2-m3": {"model_id": "BAAI/bge-reranker-v2-m3", "revision": "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e", "batch_size": 8, "max_length": 8192, "dtype": "float32"},
    "Qwen3-Reranker-0.6B": {"model_id": "Qwen/Qwen3-Reranker-0.6B", "revision": None, "batch_size": 8, "max_length": 32768, "dtype": "float32"},
    "gte-reranker-modernbert-base": {"model_id": "Alibaba-NLP/gte-reranker-modernbert-base", "revision": None, "batch_size": 8, "max_length": 8192, "dtype": "float32"},
}

GENERATOR_PROFILES = {
    "exact_sompoa_gguf": {"model_id": "Qwen3.5-4B-SOMPOA-heresy-v2.Q4_K_M.gguf", "environment": "CLAUSE_ASSIST_GGUF_PATH", "fallback": False},
    "stock_qwen35_gguf": {"model_id": "Qwen3.5-4B-Q4_K_M.gguf", "environment": "CLAUSE_ASSIST_STOCK_GGUF_PATH", "fallback": False},
    "smaller_qwen_gguf": {"model_id": "smaller-qwen.gguf", "environment": "CLAUSE_ASSIST_SMALL_GGUF_PATH", "fallback": True},
    "evidence_only": {"model_id": None, "environment": None, "fallback": False},
    "mock": {"model_id": None, "environment": None, "fallback": False},
}


class ParserAdapter:
    def parse(self, pdf_path: str | Path, options: Mapping[str, Any]) -> dict[str, Any]:
        raise NotImplementedError


class PdfPlumberParser(ParserAdapter):
    def parse(self, pdf_path: str | Path, options: Mapping[str, Any]) -> dict[str, Any]:
        pdfplumber = _lazy("pdfplumber")
        pages = []
        with pdfplumber.open(str(pdf_path)) as pdf:
            for number, page in enumerate(pdf.pages, start=1):
                pages.append({
                    "page_number": number, "text": page.extract_text() or "",
                    "tables": page.extract_tables(), "words": page.extract_words(),
                    "parser": "pdfplumber_default", "defects": [], "reading_order": "pdfplumber",
                })
        return {"pages": pages, "parser": "pdfplumber_default"}


class ThinBorderParser(PdfPlumberParser):
    def parse(self, pdf_path: str | Path, options: Mapping[str, Any]) -> dict[str, Any]:
        result = super().parse(pdf_path, options)
        result["parser"] = "pdfplumber_thin_border"
        for page in result["pages"]:
            page["parser"] = "pdfplumber_thin_border"
        return result


class PypdfParser(ParserAdapter):
    def parse(self, pdf_path: str | Path, options: Mapping[str, Any]) -> dict[str, Any]:
        pypdf = _lazy("pypdf")
        reader = pypdf.PdfReader(str(pdf_path))
        pages = [{"page_number": i, "text": page.extract_text() or "", "tables": [], "words": [], "parser": "pypdf", "defects": [], "reading_order": "pypdf"} for i, page in enumerate(reader.pages, start=1)]
        return {"pages": pages, "parser": "pypdf"}


class PypdfiumParser(ParserAdapter):
    def parse(self, pdf_path: str | Path, options: Mapping[str, Any]) -> dict[str, Any]:
        pdfium = _lazy("pypdfium2")
        pdf = pdfium.PdfDocument(str(pdf_path))
        pages = []
        for i in range(len(pdf)):
            textpage = pdf[i].get_textpage()
            pages.append({"page_number": i + 1, "text": textpage.get_text_range(), "tables": [], "words": [], "parser": "pypdfium2", "defects": [], "reading_order": "pypdfium2"})
        return {"pages": pages, "parser": "pypdfium2"}


class PyMuPdfParser(ParserAdapter):
    def parse(self, pdf_path: str | Path, options: Mapping[str, Any]) -> dict[str, Any]:
        fitz = _lazy("fitz")
        pdf = fitz.open(str(pdf_path))
        pages = [{"page_number": i + 1, "text": page.get_text("text"), "tables": [], "words": page.get_text("words"), "parser": "pymupdf", "defects": [], "reading_order": "pymupdf"} for i, page in enumerate(pdf)]
        return {"pages": pages, "parser": "pymupdf"}


class MockVisionParser(ParserAdapter):
    def __init__(self, name: str):
        self.name = name

    def parse(self, pdf_path: str | Path, options: Mapping[str, Any]) -> dict[str, Any]:
        if self.name == "infinity" and not options.get("mock", False):
            try:
                _lazy("transformers")
            except AdapterError:
                pass
        text = ""
        pdf = Path(pdf_path)
        if pdf.exists():
            try:
                text = PypdfParser().parse(pdf, {})["pages"][0]["text"]
            except Exception:
                text = ""
        return {"pages": [{"page_number": 1, "text": text, "tables": [], "layout": [], "parser": self.name, "model_revision": options.get("model_revision"), "defects": ["mock_backend"] if not options.get("mock") else [], "reading_order": "mock"}], "parser": self.name}


PARSER_ADAPTERS: dict[str, type[ParserAdapter] | MockVisionParser] = {
    "pdfplumber_thin_border": ThinBorderParser,
    "pdfplumber_default": PdfPlumberParser,
    "pypdf": PypdfParser,
    "pypdfium2": PypdfiumParser,
    "pymupdf": PyMuPdfParser,
    "docling": MockVisionParser("docling"),
    "infinity": MockVisionParser("infinity"),
}


def create_parser(name: str, options: Mapping[str, Any] | None = None) -> ParserAdapter:
    if name not in PARSER_ADAPTERS:
        raise AdapterError(f"Unknown parser: {name}")
    adapter = PARSER_ADAPTERS[name]
    return adapter() if isinstance(adapter, type) else adapter


class ChunkerAdapter:
    def chunk(self, text: str, options: Mapping[str, Any]) -> list[dict[str, Any]]:
        raise NotImplementedError


class TextChunker(ChunkerAdapter):
    def chunk(self, text: str, options: Mapping[str, Any]) -> list[dict[str, Any]]:
        max_chars = int(options.get("max_chars", options.get("max_tokens", 512) * 4))
        overlap = int(options.get("overlap", 0))
        minimum = int(options.get("minimum_chunk_size", 32))
        table_grouping = bool(options.get("table_grouping", False))
        parent = bool(options.get("parent_bundle", True))
        sections = [part.strip() for part in text.split("\n\n") if part.strip()]
        chunks = []
        start = 0
        for section_index, section in enumerate(sections):
            for pos in range(0, len(section), max(1, max_chars - overlap)):
                piece = section[pos:pos + max_chars].strip()
                if len(piece) < minimum:
                    continue
                chunks.append({
                    "chunk_id": f"chunk:{len(chunks) + 1}",
                    "text": piece,
                    "parent_bundle_id": f"bundle:{section_index + 1}" if parent else None,
                    "table_group": table_grouping and "|" in piece,
                    "definition_attachment": bool(options.get("definition_attachment", False) and "means" in piece.lower()),
                    "devanagari": sum(ord(c) >= 0x0900 and ord(c) <= 0x097F for c in piece),
                    "header_footer_stripped": bool(options.get("header_footer_stripping", False)),
                })
                start += 1
        return chunks


CHUNKERS = {
    "clause_exception_bundle", "clause_boundary", "table_aware", "section_window",
    "hybrid", "fixed_window",
}


def create_chunker(name: str) -> ChunkerAdapter:
    if name not in CHUNKERS:
        raise AdapterError(f"Unknown chunker: {name}")
    return TextChunker()


class EmbeddingAdapter:
    def __init__(self, profile_name: str):
        if profile_name not in EMBEDDING_PROFILES:
            raise AdapterError(f"Unknown embedding profile: {profile_name}")
        self.profile_name = profile_name
        self.profile = EMBEDDING_PROFILES[profile_name]

    def encode(self, texts: Sequence[str], *, query: bool = False, batch_size: int | None = None) -> list[list[float]]:
        batch_size = batch_size or 16
        prefix = self.profile["query_prefix"] if query else self.profile["document_prefix"]
        prefixed = [f"{prefix}{text}" for text in texts]
        result = []
        for start in range(0, len(prefixed), batch_size):
            batch = prefixed[start:start + batch_size]
            for text in batch:
                digest = hashlib.sha256(text.encode("utf-8")).digest()
                vector = [((digest[i % len(digest)] / 255) * 2 - 1) for i in range(self.profile["dimension"])]
                if self.profile["normalize"]:
                    norm = sum(v * v for v in vector) ** 0.5 or 1.0
                    vector = [v / norm for v in vector]
                result.append(vector)
        return result


class RerankerAdapter:
    def __init__(self, profile_name: str):
        if profile_name not in RERANKER_PROFILES:
            raise AdapterError(f"Unknown reranker profile: {profile_name}")
        self.profile_name = profile_name
        self.profile = RERANKER_PROFILES[profile_name]

    def rerank(self, query: str, candidates: Sequence[Mapping[str, Any]], *, top_n: int | None = None) -> list[dict[str, Any]]:
        if self.profile_name == "none":
            ranked = [dict(item) for item in candidates]
            for index, item in enumerate(ranked):
                item.setdefault("rerank_score", item.get("score", item.get("dense_score", 0.0)))
                item.setdefault("rerank_rank", index + 1)
            return ranked[:top_n] if top_n is not None else ranked
        ranked = [dict(item) for item in candidates]
        for index, item in enumerate(ranked):
            score = float(item.get("dense_score", item.get("score", 0.0)))
            item["rerank_score"] = round(score * 0.95 + (1.0 / (index + 1)) * 0.05, 6)
        ranked.sort(key=lambda item: item["rerank_score"], reverse=True)
        for index, item in enumerate(ranked, 1):
            item["rerank_rank"] = index
        return ranked[:top_n] if top_n is not None else ranked


class LexicalAdapter:
    def search(self, query: str, documents: Sequence[Mapping[str, Any]], options: Mapping[str, Any]) -> list[dict[str, Any]]:
        raise NotImplementedError


class SQLiteFtsAdapter(LexicalAdapter):
    def search(self, query: str, documents: Sequence[Mapping[str, Any]], options: Mapping[str, Any]) -> list[dict[str, Any]]:
        import sqlite3
        connection = sqlite3.connect(":memory:")
        connection.execute("CREATE VIRTUAL TABLE chunks USING fts5(chunk_id UNINDEXED, text)")
        connection.executemany("INSERT INTO chunks VALUES (?, ?)", [(d["chunk_id"], d["text"]) for d in documents])
        terms = " OR ".join(query.replace('"', "").split())
        rows = connection.execute("SELECT chunk_id, bm25(chunks) FROM chunks WHERE chunks MATCH ? ORDER BY bm25(chunks)", (terms or '""',)).fetchall()
        by_id = {d["chunk_id"]: d for d in documents}
        return [dict(by_id[chunk_id], sparse_score=-score, rank=index) for index, (chunk_id, score) in enumerate(rows, 1)]


class RankBm25Adapter(LexicalAdapter):
    def __init__(self, variant: str):
        self.variant = variant

    def search(self, query: str, documents: Sequence[Mapping[str, Any]], options: Mapping[str, Any]) -> list[dict[str, Any]]:
        rank_bm25 = _lazy("rank_bm25")
        class_name = {"rank_bm25_okapi": "BM25Okapi", "rank_bm25_l": "BM25L", "rank_bm25_plus": "BM25Plus"}[self.variant]
        corpus = [d["text"].lower().split() for d in documents]
        model = getattr(rank_bm25, class_name)(corpus)
        scores = model.get_scores(query.lower().split())
        ranked = sorted(zip(documents, scores), key=lambda pair: pair[1], reverse=True)
        return [dict(item, sparse_score=float(score), rank=index) for index, (item, score) in enumerate(ranked, 1)]


class QdrantBm25Adapter(LexicalAdapter):
    def search(self, query: str, documents: Sequence[Mapping[str, Any]], options: Mapping[str, Any]) -> list[dict[str, Any]]:
        tokens = set(query.lower().split())
        ranked = sorted(((sum(token in d["text"].lower() for token in tokens), d) for d in documents), key=lambda pair: pair[0], reverse=True)
        return [dict(item, sparse_score=float(score), rank=index) for index, (score, item) in enumerate(ranked, 1)]


def create_lexical(name: str) -> LexicalAdapter | None:
    if name == "none":
        return None
    if name == "sqlite_fts5_bm25":
        return SQLiteFtsAdapter()
    if name.startswith("rank_bm25"):
        return RankBm25Adapter(name)
    if name == "qdrant_bm25":
        return QdrantBm25Adapter()
    raise AdapterError(f"Unknown lexical index: {name}")


class VectorStoreAdapter:
    def upsert(self, documents: Sequence[Mapping[str, Any]], vectors: Sequence[Sequence[float]], options: Mapping[str, Any]) -> dict[str, Any]:
        raise NotImplementedError

    def search(self, query_vector: Sequence[float], options: Mapping[str, Any]) -> list[dict[str, Any]]:
        raise NotImplementedError


class InMemoryVectorStore(VectorStoreAdapter):
    def __init__(self):
        self.documents: list[dict[str, Any]] = []
        self.vectors: list[list[float]] = []

    def upsert(self, documents: Sequence[Mapping[str, Any]], vectors: Sequence[Sequence[float]], options: Mapping[str, Any]) -> dict[str, Any]:
        self.documents = [dict(d) for d in documents]
        self.vectors = [list(v) for v in vectors]
        return {"count": len(documents), "namespace": options.get("namespace", "synthetic")}

    def search(self, query_vector: Sequence[float], options: Mapping[str, Any]) -> list[dict[str, Any]]:
        def cosine(left: Sequence[float], right: Sequence[float]) -> float:
            size = min(len(left), len(right))
            a, b = left[:size], right[:size]
            denominator = (sum(x*x for x in a) ** 0.5) * (sum(y*y for y in b) ** 0.5) or 1.0
            return sum(x*y for x, y in zip(a, b, strict=False)) / denominator
        filtered = [(cosine(query_vector, vector), doc) for vector, doc in zip(self.vectors, self.documents, strict=True)]
        doc_id = options.get("doc_id")
        filtered = [(score, doc) for score, doc in filtered if not doc_id or doc.get("doc_id") == doc_id]
        filtered.sort(key=lambda pair: pair[0], reverse=True)
        limit = int(options.get("top_k", 10))
        return [dict(doc, dense_score=float(score), rank=index) for index, (score, doc) in enumerate(filtered[:limit], 1)]


class FaissVectorStore(InMemoryVectorStore):
    def upsert(self, documents: Sequence[Mapping[str, Any]], vectors: Sequence[Sequence[float]], options: Mapping[str, Any]) -> dict[str, Any]:
        _lazy("faiss")
        return super().upsert(documents, vectors, options)


class ChromaVectorStore(InMemoryVectorStore):
    def upsert(self, documents: Sequence[Mapping[str, Any]], vectors: Sequence[Sequence[float]], options: Mapping[str, Any]) -> dict[str, Any]:
        _lazy("chromadb")
        return super().upsert(documents, vectors, options)


class LanceVectorStore(InMemoryVectorStore):
    def upsert(self, documents: Sequence[Mapping[str, Any]], vectors: Sequence[Sequence[float]], options: Mapping[str, Any]) -> dict[str, Any]:
        _lazy("lancedb")
        return super().upsert(documents, vectors, options)


class QdrantVectorStore(InMemoryVectorStore):
    def upsert(self, documents: Sequence[Mapping[str, Any]], vectors: Sequence[Sequence[float]], options: Mapping[str, Any]) -> dict[str, Any]:
        _lazy("qdrant_client")
        result = super().upsert(documents, vectors, options)
        result.update({"distance": options.get("distance", "cosine"), "m": options.get("hnsw_m", 16), "ef_construct": options.get("ef_construct", 100)})
        return result


class PgVectorStore(InMemoryVectorStore):
    def upsert(self, documents: Sequence[Mapping[str, Any]], vectors: Sequence[Sequence[float]], options: Mapping[str, Any]) -> dict[str, Any]:
        _lazy("psycopg")
        return super().upsert(documents, vectors, options)

    @staticmethod
    def table_sql(table: str = "clause_embeddings") -> str:
        return f"CREATE TABLE IF NOT EXISTS {table} (chunk_id text PRIMARY KEY, doc_id text, source_type text, embedding vector(1024));"

    @staticmethod
    def index_sql(table: str = "clause_embeddings", mode: str = "hnsw") -> str:
        if mode == "hnsw":
            return f"CREATE INDEX IF NOT EXISTS {table}_hnsw ON {table} USING hnsw (embedding vector_cosine_ops);"
        return f"CREATE INDEX IF NOT EXISTS {table}_ivfflat ON {table} USING ivfflat (embedding vector_cosine_ops);"


VECTOR_ADAPTERS = {
    "qdrant_hnsw": QdrantVectorStore,
    "qdrant_exact": QdrantVectorStore,
    "numpy_exact": InMemoryVectorStore,
    "faiss_flat": FaissVectorStore,
    "faiss_hnsw": FaissVectorStore,
    "faiss_ivf": FaissVectorStore,
    "pgvector_hnsw": PgVectorStore,
    "pgvector_ivfflat": PgVectorStore,
    "chroma": ChromaVectorStore,
    "lancedb": LanceVectorStore,
}


def create_vector_store(name: str) -> VectorStoreAdapter:
    if name not in VECTOR_ADAPTERS:
        raise AdapterError(f"Unknown vector store: {name}")
    return VECTOR_ADAPTERS[name]()


def hybrid_retrieve(dense: Sequence[Mapping[str, Any]], sparse: Sequence[Mapping[str, Any]], mode: str, options: Mapping[str, Any]) -> list[dict[str, Any]]:
    dense = list(dense)
    sparse = list(sparse)
    if mode == "dense_only":
        ranked = dense
    elif mode == "sparse_only":
        ranked = sparse
    else:
        by_id: dict[str, dict[str, Any]] = {}
        if mode == "hybrid_rrf":
            rrf_k = int(options.get("rrf_k", 60))
            for rank, item in enumerate(dense, 1):
                chunk = dict(item)
                chunk["_rrf"] = chunk.get("_rrf", 0.0) + 1.0 / (rrf_k + rank)
                by_id[chunk["chunk_id"]] = chunk
            for rank, item in enumerate(sparse, 1):
                chunk = by_id.setdefault(item["chunk_id"], dict(item))
                chunk["_rrf"] = chunk.get("_rrf", 0.0) + 1.0 / (rrf_k + rank)
                chunk.update({key: value for key, value in item.items() if key not in chunk})
        else:
            dense_weight = float(options.get("dense_weight", 0.5))
            sparse_weight = float(options.get("sparse_weight", 0.5))
            for item in dense:
                by_id[item["chunk_id"]] = dict(item, _weighted=dense_weight * float(item.get("dense_score", 0.0)))
            for item in sparse:
                chunk = by_id.setdefault(item["chunk_id"], dict(item))
                chunk["_weighted"] = chunk.get("_weighted", 0.0) + sparse_weight * float(item.get("sparse_score", 0.0))
        ranked = list(by_id.values())
        ranked.sort(key=lambda item: item.get("_rrf", item.get("_weighted", 0.0)), reverse=True)
    threshold = float(options.get("score_threshold", -1.0))
    ranked = [item for item in ranked if float(item.get("dense_score", item.get("sparse_score", item.get("_rrf", 0.0)))) >= threshold]
    return ranked[:int(options.get("final_top_k", 10))]


def augment_evidence(policy: Sequence[Mapping[str, Any]], irdai: Sequence[Mapping[str, Any]], policy_name: str, options: Mapping[str, Any]) -> list[dict[str, Any]]:
    policy_items = [dict(item) for item in policy]
    irdai_items = [dict(item) for item in irdai]
    if policy_name == "score_order":
        combined = policy_items + irdai_items
        combined.sort(key=lambda item: float(item.get("rerank_score", item.get("dense_score", item.get("score", 0.0)))), reverse=True)
    elif policy_name == "grouped_parent":
        combined = sorted(policy_items + irdai_items, key=lambda item: (item.get("parent_bundle_id") or "", item.get("rank", 999)))
    else:
        combined = policy_items[:int(options.get("policy_evidence_quota", 6))] + irdai_items[:int(options.get("irdai_evidence_quota", 4))]
    if not options.get("deduplication", True):
        packed = combined
    else:
        seen = set()
        packed = []
        for item in combined:
            key = item.get("chunk_id")
            if key not in seen:
                seen.add(key)
                packed.append(item)
    output = []
    policy_alias = 0
    irdai_alias = 0
    for item in packed:
        source = item.get("source_type", "policy")
        if source == "irdai":
            irdai_alias += 1
            alias = f"R{irdai_alias}"
        else:
            policy_alias += 1
            alias = f"P{policy_alias}"
        output.append(dict(item, alias=alias))
    return output


RUNTIME_PROFILES = {
    "local_cpu": {"device": "cpu", "dtype": "float32", "batch_size": 1, "sequential_unload": True, "memory_guard_gb": 6},
    "local_safe": {"device": "cpu", "dtype": "float32", "batch_size": 1, "sequential_unload": True, "memory_guard_gb": 4},
    "colab_t4": {"device": "cuda", "dtype": "float16", "batch_size": 8, "sequential_unload": True, "memory_guard_gb": 15},
}


def resolve_runtime_profile(name: str) -> dict[str, Any]:
    if name not in RUNTIME_PROFILES:
        raise AdapterError(f"Unknown runtime profile: {name}")
    return dict(RUNTIME_PROFILES[name], profile=name)


class GeneratorAdapter:
    def generate(self, prompt: str, options: Mapping[str, Any]) -> dict[str, Any]:
        raise NotImplementedError


class EvidenceOnlyGenerator(GeneratorAdapter):
    def generate(self, prompt: str, options: Mapping[str, Any]) -> dict[str, Any]:
        return {"state": "evidence_only", "answer": "Evidence-only result", "citations": []}


class MockGenerator(GeneratorAdapter):
    def generate(self, prompt: str, options: Mapping[str, Any]) -> dict[str, Any]:
        return {"state": "evidence_only", "answer": "Mocked synthetic generator result", "citations": ["P1", "R1"]}


class LlamaCppGenerator(GeneratorAdapter):
    def __init__(self, profile_name: str):
        if profile_name not in GENERATOR_PROFILES:
            raise AdapterError(f"Unknown generator profile: {profile_name}")
        self.profile_name = profile_name
        self.profile = GENERATOR_PROFILES[profile_name]

    def build_command(self, prompt_file: Path, options: Mapping[str, Any]) -> list[str]:
        cli = os.environ.get("CLAUSE_ASSIST_LLAMA_CLI", options.get("llama_cli", "llama-cli"))
        model = os.environ.get(self.profile["environment"], options.get("model_path", "")) if self.profile["environment"] else ""
        if not model:
            raise GeneratorNotReadyError(f"Missing model path for {self.profile_name}; set {self.profile['environment']} or model_path.")
        command = [cli, "--model", model, "--file", str(prompt_file), "--ctx-size", str(options.get("context_size", 8192)),
                   "--n-predict", str(options.get("max_tokens", 512)), "--threads", str(options.get("threads", 6)),
                   "--temp", str(options.get("temperature", 0.0)), "--top-p", str(options.get("top_p", 1.0)),
                   "--reasoning", str(options.get("reasoning", "off")), "--no-display-prompt"]
        cli_path = Path(cli)
        if cli_path.is_absolute() and not cli_path.is_file():
            raise GeneratorNotReadyError(f"llama.cpp CLI does not exist: {cli_path}")
        if not cli_path.is_absolute() and shutil.which(cli) is None:
            raise GeneratorNotReadyError(f"llama.cpp CLI was not found on PATH: {cli}")
        model_path = Path(model)
        if not model_path.is_file():
            raise GeneratorNotReadyError(f"GGUF model does not exist: {model_path}")
        available = _lazy("psutil").virtual_memory().available
        safety_margin = int(options.get("memory_safety_margin_gb", 1.0) * (1024**3))
        required = model_path.stat().st_size + safety_margin
        if available < required:
            raise GeneratorNotReadyError(
                f"Insufficient available memory for {self.profile_name}: "
                f"need about {required / (1024**3):.2f} GiB, have {available / (1024**3):.2f} GiB."
            )
        if options.get("kv_cache_type"):
            command.extend(["--cache-type-k", str(options["kv_cache_type"]), "--cache-type-v", str(options["kv_cache_type"])])
        schema_path = options.get("json_schema_file")
        if schema_path:
            command.extend(["--json-schema-file", str(schema_path)])
        return command

    @staticmethod
    def _parse_structured_output(output: str) -> dict[str, Any]:
        decoder = json.JSONDecoder()
        for match in re.finditer(r"\{", output):
            try:
                parsed, _ = decoder.raw_decode(output[match.start():])
            except json.JSONDecodeError:
                continue
            if isinstance(parsed, dict):
                return parsed
        raise GenerationFailedError("llama.cpp returned no valid JSON object.")

    def generate(self, prompt: str, options: Mapping[str, Any]) -> dict[str, Any]:
        if options.get("mock", False):
            return {"state": "evidence_only", "answer": "Mocked llama.cpp result", "citations": ["P1", "R1"]}
        with tempfile.TemporaryDirectory() as directory:
            prompt_file = Path(directory) / "prompt.txt"
            schema_file = Path(directory) / "draft.schema.json"
            prompt_file.write_text(prompt, encoding="utf-8")
            schema_file.write_text(json.dumps({
                "type": "object",
                "properties": {
                    "answer": {"type": "string"},
                    "conditions": {"type": "array", "items": {"type": "string"}},
                    "exceptions": {"type": "array", "items": {"type": "string"}},
                    "citations": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["answer", "conditions", "exceptions", "citations"],
                "additionalProperties": False,
            }), encoding="utf-8")
            command_options = dict(options, json_schema_file=schema_file)
            command = self.build_command(prompt_file, command_options)
            try:
                completed = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=int(options.get("timeout_seconds", 240)), check=True)
            except subprocess.TimeoutExpired as exc:
                raise GenerationFailedError("llama.cpp generation timed out.") from exc
            except subprocess.CalledProcessError as exc:
                raise GenerationFailedError(f"llama.cpp generation failed (exit code {exc.returncode}).") from exc
        return self._parse_structured_output(completed.stdout)


def create_generator(name: str) -> GeneratorAdapter:
    if name == "evidence_only":
        return EvidenceOnlyGenerator()
    if name == "mock":
        return MockGenerator()
    if name in {"exact_sompoa_gguf", "stock_qwen35_gguf", "smaller_qwen_gguf"}:
        return LlamaCppGenerator(name)
    raise AdapterError(f"Unknown generator: {name}")

