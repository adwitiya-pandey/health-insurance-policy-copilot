import argparse
import json
from pathlib import Path


def compare(run_dirs: list[str], output_dir: str) -> dict:
    manifests = []
    for run_dir in run_dirs:
        path = Path(run_dir) / "manifest.json"
        manifests.append(json.loads(path.read_text(encoding="utf-8")) if path.exists() else {})
    config_diffs = [
        {"run": run_dir, "config": manifest.get("resolved_config", {})}
        for run_dir, manifest in zip(run_dirs, manifests, strict=True)
    ]
    report = {"config_diffs": config_diffs, "metric_diffs": {}, "case_results": []}
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "comparison.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (destination / "comparison.md").write_text("# Run comparison\n\nSynthetic run comparison only.\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("runs", nargs="+")
    parser.add_argument("--output", default="reports/runs/comparison")
    args = parser.parse_args()
    print(json.dumps(compare(args.runs, args.output), indent=2))
