from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Sequence

from qdrant_client import QdrantClient, models

from clause_assist.contracts import ChunkRecord, SourceType
from clause_assist.embeddings import SparseEmbedding

POLICY_COLLECTION = "clause_assist_policy"
REGULATORY_COLLECTION = "clause_assist_regulatory"
DENSE_VECTOR_NAME = "dense"
SPARSE_VECTOR_NAME = "sparse"
PAYLOAD_INDEXES = {
    "doc_id": models.PayloadSchemaType.KEYWORD,
    "source_type": models.PayloadSchemaType.KEYWORD,
    "document_role": models.PayloadSchemaType.KEYWORD,
    "variant_applicability": models.PayloadSchemaType.KEYWORD,
    "audit_status": models.PayloadSchemaType.KEYWORD,
    "quarantined": models.PayloadSchemaType.BOOL,
}


@dataclass(frozen=True)
class VectorizedChunk:
    chunk: ChunkRecord
    dense: list[float]
    sparse: SparseEmbedding


@dataclass(frozen=True)
class SearchHit:
    chunk: ChunkRecord
    score: float


class QdrantVectorStore:
    def __init__(
        self,
        *,
        url: str,
        dense_dimension: int = 1024,
        policy_collection: str = POLICY_COLLECTION,
        regulatory_collection: str = REGULATORY_COLLECTION,
        hnsw_m: int = 16,
        hnsw_ef_construct: int = 100,
        timeout: int = 10,
    ) -> None:
        if dense_dimension != 1024:
            raise ValueError("D05 requires 1024-dimensional dense vectors.")
        if hnsw_m < 2 or hnsw_ef_construct < hnsw_m:
            raise ValueError("Invalid HNSW construction parameters.")
        self.policy_collection = policy_collection
        self.regulatory_collection = regulatory_collection
        self.dense_dimension = dense_dimension
        self.hnsw_m = hnsw_m
        self.hnsw_ef_construct = hnsw_ef_construct
        self._client = QdrantClient(url=url, timeout=timeout)
        self._initialized = False

    def close(self) -> None:
        self._client.close()

    def initialize(self) -> None:
        self._client.get_collections()
        self._ensure_collection(self.policy_collection)
        self._ensure_collection(self.regulatory_collection)
        self._initialized = True

    def _ensure_collection(self, collection_name: str) -> None:
        if not self._client.collection_exists(collection_name):
            self._client.create_collection(
                collection_name=collection_name,
                vectors_config={
                    DENSE_VECTOR_NAME: models.VectorParams(
                        size=self.dense_dimension,
                        distance=models.Distance.COSINE,
                        hnsw_config=models.HnswConfigDiff(
                            m=self.hnsw_m,
                            ef_construct=self.hnsw_ef_construct,
                        ),
                    )
                },
                sparse_vectors_config={
                    SPARSE_VECTOR_NAME: models.SparseVectorParams(
                        index=models.SparseIndexParams(on_disk=False),
                        modifier=models.Modifier.IDF,
                    )
                },
            )
        else:
            self._validate_collection(collection_name)

        for field_name, schema in PAYLOAD_INDEXES.items():
            self._client.create_payload_index(
                collection_name=collection_name,
                field_name=field_name,
                field_schema=schema,
                wait=True,
            )

    def _validate_collection(self, collection_name: str) -> None:
        info = self._client.get_collection(collection_name)
        vectors = info.config.params.vectors
        sparse_vectors = info.config.params.sparse_vectors or {}
        if not isinstance(vectors, dict) or DENSE_VECTOR_NAME not in vectors:
            raise ValueError(f"{collection_name} does not have a named dense vector.")
        dense = vectors[DENSE_VECTOR_NAME]
        if dense.size != self.dense_dimension or dense.distance != models.Distance.COSINE:
            raise ValueError(f"{collection_name} dense vector config does not match D05.")
        if dense.hnsw_config is None:
            raise ValueError(f"{collection_name} must use a dense HNSW index.")
        if (
            dense.hnsw_config.m != self.hnsw_m
            or dense.hnsw_config.ef_construct != self.hnsw_ef_construct
        ):
            raise ValueError(f"{collection_name} HNSW config does not match the configured values.")
        sparse = sparse_vectors.get(SPARSE_VECTOR_NAME)
        if sparse is None or sparse.modifier != models.Modifier.IDF:
            raise ValueError(f"{collection_name} sparse vector config does not use IDF.")

    def upsert(self, chunks: Sequence[VectorizedChunk], *, batch_size: int = 64) -> int:
        if not self._initialized:
            raise RuntimeError("Initialize Qdrant collections and payload indexes before ingest.")
        if batch_size < 1:
            raise ValueError("batch_size must be positive.")
        for start in range(0, len(chunks), batch_size):
            batch = chunks[start : start + batch_size]
            grouped: dict[str, list[models.PointStruct]] = {
                self.policy_collection: [],
                self.regulatory_collection: [],
            }
            for item in batch:
                if len(item.dense) != self.dense_dimension:
                    raise ValueError(f"{item.chunk.chunk_id}: dense vector has the wrong dimension.")
                if len(item.sparse.indices) != len(item.sparse.values):
                    raise ValueError(f"{item.chunk.chunk_id}: sparse vector index/value lengths differ.")
                collection = self._collection_for(item.chunk.source_type)
                grouped[collection].append(
                    models.PointStruct(
                        id=str(uuid.uuid5(uuid.NAMESPACE_URL, item.chunk.chunk_id)),
                        vector={
                            DENSE_VECTOR_NAME: item.dense,
                            SPARSE_VECTOR_NAME: models.SparseVector(
                                indices=item.sparse.indices,
                                values=item.sparse.values,
                            ),
                        },
                        payload=item.chunk.model_dump(mode="json"),
                    )
                )
            for collection, points in grouped.items():
                if points:
                    self._client.upsert(
                        collection_name=collection,
                        points=points,
                        wait=True,
                    )
        return len(chunks)

    def hybrid_search(
        self,
        *,
        source_type: SourceType,
        dense_query: list[float],
        sparse_query: SparseEmbedding,
        limit: int,
        selected_doc_id: str | None = None,
    ) -> list[SearchHit]:
        if not self._initialized:
            raise RuntimeError("Initialize Qdrant collections and payload indexes before retrieval.")
        if limit < 1:
            raise ValueError("limit must be positive.")
        if len(dense_query) != self.dense_dimension:
            raise ValueError(f"Expected a {self.dense_dimension}-dimensional dense query.")
        if len(sparse_query.indices) != len(sparse_query.values):
            raise ValueError("Sparse query index/value lengths differ.")
        policy_doc_id = selected_doc_id if source_type == "policy" else None
        if source_type == "policy" and policy_doc_id is None:
            raise ValueError("Policy retrieval requires a selected doc_id.")
        conditions: list[models.Condition] = [
            models.FieldCondition(
                key="source_type",
                match=models.MatchValue(value=source_type),
            ),
            models.FieldCondition(
                key="audit_status",
                match=models.MatchValue(value="audited"),
            ),
            models.FieldCondition(
                key="quarantined",
                match=models.MatchValue(value=False),
            ),
        ]
        if policy_doc_id is not None:
            conditions.append(
                models.FieldCondition(
                    key="doc_id",
                    match=models.MatchValue(value=policy_doc_id),
                )
            )
        query_filter = models.Filter(must=conditions)
        response = self._client.query_points(
            collection_name=self._collection_for(source_type),
            prefetch=[
                models.Prefetch(
                    query=dense_query,
                    using=DENSE_VECTOR_NAME,
                    limit=limit,
                    filter=query_filter,
                ),
                models.Prefetch(
                    query=models.SparseVector(
                        indices=sparse_query.indices,
                        values=sparse_query.values,
                    ),
                    using=SPARSE_VECTOR_NAME,
                    limit=limit,
                    filter=query_filter,
                ),
            ],
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            query_filter=query_filter,
            limit=limit,
            with_payload=True,
        )
        hits = []
        for point in response.points:
            if point.payload is None:
                raise ValueError(f"Qdrant point {point.id} has no chunk payload.")
            chunk = ChunkRecord.model_validate(point.payload)
            if chunk.source_type != source_type:
                raise ValueError("Qdrant returned a chunk from the wrong source pool.")
            if policy_doc_id is not None and chunk.doc_id != policy_doc_id:
                raise ValueError("Qdrant violated the selected-policy hard filter.")
            hits.append(SearchHit(chunk=chunk, score=float(point.score)))
        return hits

    def _collection_for(self, source_type: SourceType) -> str:
        return (
            self.policy_collection
            if source_type == "policy"
            else self.regulatory_collection
        )
