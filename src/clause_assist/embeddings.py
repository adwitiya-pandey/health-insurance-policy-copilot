from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from clause_assist.integrity import verify_sha256

@dataclass(frozen=True)
class SparseEmbedding:
    indices: list[int]
    values: list[float]


class QwenTextEncoder:
    def __init__(
        self,
        model_path: Path,
        *,
        query_instruction: str,
        device: str = "cpu",
        expected_dimension: int = 1024,
        expected_weights_sha256: str | None = None,
    ) -> None:
        if not model_path.is_dir():
            raise FileNotFoundError(f"Embedding checkpoint directory not found: {model_path}")
        if expected_weights_sha256:
            verify_sha256(
                model_path / "model.safetensors",
                expected_weights_sha256,
                label="Embedding checkpoint",
            )
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

        from sentence_transformers import SentenceTransformer

        self._query_instruction = query_instruction.strip()
        if not self._query_instruction:
            raise ValueError("query_instruction must not be empty.")
        self._model = SentenceTransformer(
            str(model_path),
            device=device,
            local_files_only=True,
            trust_remote_code=False,
        )
        dimension = self._model.get_embedding_dimension()
        if dimension != expected_dimension:
            raise ValueError(
                f"Expected {expected_dimension}-dimensional embeddings, got {dimension}."
            )
        self.dimension = dimension

    def encode_documents(
        self,
        texts: Sequence[str],
        *,
        batch_size: int = 16,
    ) -> list[list[float]]:
        if not texts:
            return []
        matrix = self._model.encode(
            list(texts),
            batch_size=batch_size,
            prompt="",
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return [[float(value) for value in row] for row in matrix]

    def encode_query(self, query: str) -> list[float]:
        if not query.strip():
            raise ValueError("query must not be empty.")
        prompt = f"Instruct: {self._query_instruction}\nQuery: "
        vector = self._model.encode_query(
            query,
            prompt=prompt,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return [float(value) for value in vector]


class FastEmbedBM25Encoder:
    def __init__(
        self,
        *,
        model_name: str = "Qdrant/bm25",
        cache_dir: Path | None = None,
        threads: int | None = None,
        expected_revision: str | None = None,
    ) -> None:
        if expected_revision and cache_dir:
            snapshot = cache_dir / "models--Qdrant--bm25" / "snapshots" / expected_revision
            if not snapshot.is_dir():
                raise FileNotFoundError(
                    f"FastEmbed BM25 revision {expected_revision} is not cached at {snapshot}"
                )
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

        from fastembed import SparseTextEmbedding

        self.model_name = model_name
        self._model = SparseTextEmbedding(
            model_name=model_name,
            cache_dir=str(cache_dir) if cache_dir else None,
            threads=threads,
        )

    def encode_documents(
        self,
        texts: Iterable[str],
    ) -> list[SparseEmbedding]:
        return [
            SparseEmbedding(
                indices=[int(index) for index in item.indices],
                values=[float(value) for value in item.values],
            )
            for item in self._model.passage_embed(texts)
        ]

    def encode_query(self, query: str) -> SparseEmbedding:
        if not query.strip():
            raise ValueError("query must not be empty.")
        item = next(iter(self._model.query_embed(query)))
        return SparseEmbedding(
            indices=[int(index) for index in item.indices],
            values=[float(value) for value in item.values],
        )
