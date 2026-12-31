import argparse
import json
from pathlib import Path

from clause_assist.experiments import load_experiment, run_manifest
from clause_assist.metrics import RetrievalCase, governing_recall_at_k, precision_at_k, mean_reciprocal_rank, ndcg_at_k


def evaluate(dataset_path: str, config_path: str, output_dir: str) -> dict:
    config = load_experiment(config_path)
    rows = [json.loads(line) for line in Path(dataset_path).read_text(encoding="utf-8").splitlines() if line.strip()]
    results = []
    metric_cases = []
    for row in rows:
        relevant = set(row.get("relevant_chunk_ids") or [])
        retrieved = [row.get("candidate_chunk_id")] if row.get("candidate_chunk_id") else []
        relevance = {item: 2 for item in relevant}
        metric_cases.append(RetrievalCase(tuple(retrieved), relevance))
        results.append({
            "case_id": row["case_id"],
            "doc_id": row["doc_id"],
            "retrieved_ids": retrieved,
            "ranks": list(range(1, len(retrieved) + 1)),
            "scores": [1.0] * len(retrieved),
            "latency_ms": 0,
            "hit": bool(relevant.intersection(retrieved)),
        })
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    manifest = run_manifest(config, "evaluate_retrieval", destination)
    metrics = {
        "labeled": bool(metric_cases),
        "Recall@5": governing_recall_at_k(metric_cases, 5).value,
        "Recall@10": governing_recall_at_k(metric_cases, 10).value,
        "Precision@5": precision_at_k(metric_cases, 5).value,
        "Precision@10": precision_at_k(metric_cases, 10).value,
        "MRR": mean_reciprocal_rank(metric_cases).value,
        "nDCG@10": ndcg_at_k(metric_cases, 10).value,
        "policy": {"Recall@5": governing_recall_at_k(metric_cases, 5).value},
        "irdai": {"Recall@5": None},
    }
    report = {"config_hash": manifest["config_hash"], "cases": results, "metrics": metrics}
    (destination / "retrieval_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--output", default="reports/runs/retrieval")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.dataset, args.config, args.output), indent=2))
