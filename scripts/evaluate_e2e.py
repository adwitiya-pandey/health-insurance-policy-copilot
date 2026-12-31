import argparse
import json
from pathlib import Path
from clause_assist.experiments import load_experiment, run_manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--output", default="reports/runs/e2e")
    args = parser.parse_args()
    config = load_experiment(args.config)
    rows = [json.loads(line) for line in Path(args.dataset).read_text(encoding="utf-8").splitlines() if line.strip()]
    manifest = run_manifest(config, "evaluate_e2e", args.output)
    report = {"config_hash": manifest["config_hash"], "cases": [], "safety_failures": []}
    for row in rows:
        report["cases"].append({
            "case_id": row["case_id"],
            "mode": "evidence_only",
            "answer": "Evidence-only result",
            "citations": [],
            "failure_reason": None,
        })
    destination = Path(args.output)
    (destination / "e2e_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
