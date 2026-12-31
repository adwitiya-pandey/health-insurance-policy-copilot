from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from clause_assist.embeddings import FastEmbedBM25Encoder, QwenTextEncoder
from clause_assist.vector_store import QdrantVectorStore, SearchHit


@dataclass(frozen=True)
class RerankedHit:
    hit: SearchHit
    score: float


class HybridRetriever:
    def __init__(
        self,
        *,
        store: QdrantVectorStore,
        dense_encoder: QwenTextEncoder,
        sparse_encoder: FastEmbedBM25Encoder,
        prefetch_limit: int = 30,
        result_limit: int = 10,
    ) -> None:
        if prefetch_limit < result_limit or result_limit < 1:
            raise ValueError("prefetch_limit must be >= result_limit and both must be positive.")
        self.store = store
        self.dense_encoder = dense_encoder
        self.sparse_encoder = sparse_encoder
        self.prefetch_limit = prefetch_limit
        self.result_limit = result_limit

    def retrieve(
        self,
        question: str,
        *,
        selected_doc_id: str,
    ) -> tuple[list[SearchHit], list[SearchHit]]:
        dense = self.dense_encoder.encode_query(question)
        sparse = self.sparse_encoder.encode_query(question)
        policy_hits = self.store.hybrid_search(
            source_type="policy",
            dense_query=dense,
            sparse_query=sparse,
            limit=self.prefetch_limit,
            selected_doc_id=selected_doc_id,
        )
        regulatory_hits = self.store.hybrid_search(
            source_type="regulatory",
            dense_query=dense,
            sparse_query=sparse,
            limit=self.prefetch_limit,
        )
        return (
            policy_hits,
            regulatory_hits,
        )


class BGEReranker:
    def __init__(
        self,
        *,
        model_path: Path,
        device: str = "cpu",
        expected_weights_sha256: str | None = None,
    ) -> None:
        if not model_path.is_dir():
            raise FileNotFoundError(f"Reranker checkpoint directory not found: {model_path}")
        if expected_weights_sha256:
            from clause_assist.integrity import verify_sha256

            verify_sha256(
                model_path / "model.safetensors",
                expected_weights_sha256,
                label="Reranker checkpoint",
            )
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

        from sentence_transformers import CrossEncoder

        self._model = CrossEncoder(
            str(model_path),
            device=device,
            local_files_only=True,
            trust_remote_code=False,
        )

    def rerank(
        self,
        question: str,
        hits: Sequence[SearchHit],
        *,
        limit: int,
        batch_size: int = 16,
    ) -> list[RerankedHit]:
        if limit < 1 or batch_size < 1:
            raise ValueError("limit and batch_size must be positive.")
        if not hits:
            return []
        pairs = [(question, hit.chunk.excerpt_text) for hit in hits]
        scores = self._model.predict(
            pairs,
            batch_size=batch_size,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        if len(scores) != len(hits):
            raise ValueError("Reranker returned a different number of scores than input pairs.")
        ranked = [
            RerankedHit(hit=hit, score=float(score))
            for hit, score in zip(hits, scores)
        ]
        ranked.sort(key=lambda result: (-result.score, -result.hit.score, result.hit.chunk.chunk_id))
        return ranked[:limit]
