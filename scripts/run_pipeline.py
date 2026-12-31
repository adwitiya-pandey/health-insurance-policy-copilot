from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from clause_assist.augmenter import ContextBuilder
from clause_assist.config import PROJECT_ROOT, configured_path, load_config
from clause_assist.corpus_selection import SLICE_SEED, build_provisional_slice
from clause_assist.contracts import CorpusDocument
from clause_assist.embeddings import FastEmbedBM25Encoder, QwenTextEncoder
from clause_assist.generation.local_llama import LlamaCppGenerator
from clause_assist.infinity_parser import InfinityPageParser
from clause_assist.pipeline import (
    ClauseAssistPipeline,
    corpus_document_from_manifest,
    ingest_pdf,
)
from clause_assist.pdf_loader import ParserType
from clause_assist.retrieval import BGEReranker, HybridRetriever
from clause_assist.vector_store import QdrantVectorStore


def _read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return value


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _manifest_path(argument: str | None, config: dict[str, Any]) -> Path:
    return (
        Path(argument)
        if argument
        else configured_path(config["paths"]["manifest"])
    )


def _documents(manifest: dict[str, Any]) -> dict[str, CorpusDocument]:
    items = manifest.get("documents")
    if not isinstance(items, list):
        raise ValueError("Corpus manifest must contain a documents list.")
    result = {}
    for item in items:
        document = corpus_document_from_manifest(item)
        if document.doc_id in result:
            raise ValueError(f"Corpus manifest contains duplicate doc_id {document.doc_id}.")
        result[document.doc_id] = document
    return result


def _encoders(config: dict[str, Any]) -> tuple[QwenTextEncoder, FastEmbedBM25Encoder]:
    device = config["runtime"]["device"]
    dense = QwenTextEncoder(
        configured_path(config["paths"]["embedder"]),
        query_instruction=config["models"]["embedder"]["query_instruction"],
        device=device,
        expected_dimension=int(config["models"]["embedder"]["dimension"]),
        expected_weights_sha256=config["models"]["embedder"]["weights_sha256"],
    )
    sparse = FastEmbedBM25Encoder(
        model_name=config["models"]["sparse"]["name"],
        cache_dir=configured_path(config["paths"]["fastembed_cache"]),
        expected_revision=config["models"]["sparse"]["revision"],
    )
    return dense, sparse


def _store(config: dict[str, Any]) -> QdrantVectorStore:
    qdrant = config["qdrant"]
    return QdrantVectorStore(
        url=config["paths"]["qdrant_url"],
        dense_dimension=int(qdrant["dense_dimension"]),
        policy_collection=qdrant["policy_collection"],
        regulatory_collection=qdrant["regulatory_collection"],
        hnsw_m=int(qdrant["hnsw_m"]),
        hnsw_ef_construct=int(qdrant["hnsw_ef_construct"]),
    )


def _run_select(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest)
    output_path = Path(args.output)
    manifest = _read_json(manifest_path)
    result = build_provisional_slice(manifest, sample_size=20, seed=args.seed)
    result["manifest_path"] = str(manifest_path.resolve())
    _write_json(output_path, result)
    print(
        json.dumps(
            {
                "status": "created",
                "output": str(output_path.resolve()),
                "seed": result["seed"],
                "eligible_policy_count": result["eligible_policy_count"],
                "selected_policy_count": sum(
                    item["source_type"] == "policy" for item in result["documents"]
                ),
                "selected_regulatory_count": sum(
                    item["source_type"] == "regulatory" for item in result["documents"]
                ),
                "identity_status": result["identity_status"],
                "answering_enabled": result["answering_enabled"],
            },
            indent=2,
        )
    )
    return 0


def _run_ingest(args: argparse.Namespace) -> int:
    config = load_config(args.profile)
    manifest_path = _manifest_path(args.manifest, config)
    slice_path = (
        Path(args.slice_manifest)
        if args.slice_manifest
        else configured_path(config["paths"]["slice_manifest"])
    )
    corpus_root = (
        Path(args.corpus_root)
        if args.corpus_root
        else configured_path(config["paths"]["corpus"])
    )
    report_dir = (
        Path(args.report_dir)
        if args.report_dir
        else configured_path(config["paths"]["extraction_reports"])
    )
    manifest = _read_json(manifest_path)
    selection = _read_json(slice_path)
    if selection.get("answering_enabled") is not False or selection.get("identity_status") != "provisional":
        raise ValueError("D01 slice must remain provisional and have answering disabled.")
    selected = selection.get("documents")
    if not isinstance(selected, list) or len(selected) != 26:
        raise ValueError("D01 slice must contain exactly 20 policy and 6 IRDAI documents.")
    selected_counts = {
        source_type: sum(item.get("source_type") == source_type for item in selected)
        for source_type in ("policy", "regulatory")
    }
    if selected_counts != {"policy": 20, "regulatory": 6}:
        raise ValueError(f"D01 slice counts are invalid: {selected_counts}.")
    manifest_docs = _documents(manifest)

    parser_type: ParserType = args.parser_type or config["parser"]["type"]
    if parser_type not in {"pdfplumber", "infinity"}:
        raise ValueError(f"Unsupported PDF parser type: {parser_type}")
    store = _store(config)
    page_image_parser = None
    results = []
    try:
        store.initialize()
        if parser_type == "infinity":
            infinity = config["parser"]["infinity"]
            page_image_parser = InfinityPageParser(
                model_path=configured_path(config["paths"]["infinity_parser"]),
                model_revision=infinity["model_revision"],
                weights_file=infinity["weights_file"],
                expected_weights_sha256=infinity["weights_sha256"],
                device=infinity["device"],
                dtype=infinity["dtype"],
                max_new_tokens=int(infinity["max_new_tokens"]),
                min_pixels=int(infinity["min_pixels"]),
                max_pixels=int(infinity["max_pixels"]),
                prompt_version=infinity["prompt_version"],
            )
        dense_encoder, sparse_encoder = _encoders(config)
        for item in selected:
            document = manifest_docs.get(item.get("doc_id"))
            if document is None:
                raise ValueError(f"Selected document is absent from the source manifest: {item.get('doc_id')}")
            if document.sha256 != item.get("sha256"):
                raise ValueError(f"Selected document hash differs from the source manifest: {document.doc_id}")
            pdf_path = corpus_root / item["relative_pdf_path"]
            result = ingest_pdf(
                pdf_path=pdf_path,
                document=document,
                dense_encoder=dense_encoder,
                sparse_encoder=sparse_encoder,
                store=store,
                report_dir=report_dir,
                parser_type=parser_type,
                page_image_parser=page_image_parser,
                infinity_render_scale=int(config["parser"]["infinity"]["render_scale"]),
                max_chunk_chars=int(config["chunking"]["max_chars"]),
                embedding_batch_size=int(config["chunking"]["embedding_batch_size"]),
            )
            results.append(result.__dict__)
    finally:
        try:
            if page_image_parser is not None:
                page_image_parser.close()
        finally:
            store.close()

    summary = {
        "status": "complete",
        "parser": parser_type,
        "slice_manifest": str(slice_path.resolve()),
        "seed": selection["seed"],
        "document_count": len(results),
        "indexed_chunks": sum(item["indexed_chunk_count"] for item in results),
        "quarantined_pages": sum(item["quarantined_page_count"] for item in results),
        "defects": sum(item["defect_count"] for item in results),
        "documents": results,
    }
    report_path = report_dir / "ingest-summary.json"
    _write_json(report_path, summary)
    print(json.dumps({**summary, "summary_report": str(report_path.resolve())}, indent=2))
    return 0


def _run_ask(args: argparse.Namespace) -> int:
    config = load_config(args.profile)
    manifest = _read_json(_manifest_path(args.manifest, config))
    documents = _documents(manifest)
    selected = documents.get(args.selected_doc_id)
    if selected is None:
        raise ValueError("selected_doc_id does not exist in the source manifest.")
    if (
        selected.source_type != "policy"
        or selected.document_role != "base_retail_health"
        or selected.line_of_business != "health"
        or selected.audit_status != "audited"
        or selected.quarantined
        or not selected.owner_audit_confirmed
    ):
        raise ValueError(
            "The selected wording is provisional, unaudited, or quarantined; answering is disabled."
        )

    store = _store(config)
    try:
        store.initialize()
        dense_encoder, sparse_encoder = _encoders(config)
        reranker = BGEReranker(
            model_path=configured_path(config["paths"]["reranker"]),
            device=config["runtime"]["device"],
            expected_weights_sha256=config["models"]["reranker"]["weights_sha256"],
        )
        generator_settings = config["runtime"]
        generator = LlamaCppGenerator(
            executable=configured_path(config["paths"]["llama_cli"]),
            model_path=configured_path(config["paths"]["generator_model"]),
            threads=int(generator_settings["threads"]),
            context_size=int(generator_settings["context_size"]),
            max_tokens=int(generator_settings["max_generation_tokens"]),
            timeout_seconds=int(generator_settings["generation_timeout_seconds"]),
            expected_model_sha256=config["models"]["generator"]["sha256"],
        )
        retriever = HybridRetriever(
            store=store,
            dense_encoder=dense_encoder,
            sparse_encoder=sparse_encoder,
            prefetch_limit=int(config["retrieval"]["prefetch_limit"]),
            result_limit=int(config["retrieval"]["max_results_per_pool"]),
        )
        builder = ContextBuilder(
            max_context_chars=int(config["retrieval"]["context_max_chars"]),
            max_per_pool=int(config["retrieval"]["context_max_per_pool"]),
        )
        pipeline = ClauseAssistPipeline(
            documents=documents,
            retriever=retriever,
            reranker=reranker,
            context_builder=builder,
            generator=generator,
        )
        result = pipeline.ask(
            selected_doc_id=args.selected_doc_id,
            question=args.question,
        )
    finally:
        store.close()

    print(
        json.dumps(
            {
                "draft": result.draft.model_dump(mode="json"),
                "evidence": [
                    {
                        "reference": item.reference.model_dump(mode="json"),
                        "excerpt_text": item.excerpt_text,
                    }
                    for item in result.context.evidence
                ],
                "counts": {
                    "policy_retrieved": result.policy_retrieved,
                    "regulatory_retrieved": result.regulatory_retrieved,
                    "policy_reranked": result.policy_reranked,
                    "regulatory_reranked": result.regulatory_reranked,
                },
                "generator_status": result.generator_status,
                "fallback_reason": result.fallback_reason,
                "elapsed_seconds": round(result.elapsed_seconds, 3),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cashless clause-assist data and retrieval pipeline")
    commands = parser.add_subparsers(dest="command", required=True)

    select_parser = commands.add_parser("select", help="Create the deterministic provisional D01 slice")
    select_parser.add_argument(
        "--manifest",
        default=str(PROJECT_ROOT / "artifacts" / "corpus" / "manifest.json"),
    )
    select_parser.add_argument(
        "--output",
        default=str(PROJECT_ROOT / "artifacts" / "corpus" / "d01-provisional-slice.json"),
    )
    select_parser.add_argument("--seed", type=int, default=SLICE_SEED)
    select_parser.set_defaults(run=_run_select)

    ingest_parser = commands.add_parser("ingest", help="Extract, chunk, embed, and upsert the D01 slice")
    ingest_parser.add_argument("--profile", choices=("local_cpu", "colab_t4"), default="local_cpu")
    ingest_parser.add_argument(
        "--parser-type",
        choices=("pdfplumber", "infinity"),
        help="Override parser.type from the selected profile.",
    )
    ingest_parser.add_argument("--manifest")
    ingest_parser.add_argument("--slice-manifest")
    ingest_parser.add_argument("--corpus-root")
    ingest_parser.add_argument("--report-dir")
    ingest_parser.set_defaults(run=_run_ingest)

    ask_parser = commands.add_parser("ask", help="Retrieve, rerank, augment, and generate one draft")
    ask_parser.add_argument("--profile", choices=("local_cpu", "colab_t4"), default="local_cpu")
    ask_parser.add_argument("--manifest")
    ask_parser.add_argument("--selected-doc-id", required=True)
    ask_parser.add_argument("--question", required=True)
    ask_parser.set_defaults(run=_run_ask)

    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    raise SystemExit(main())
