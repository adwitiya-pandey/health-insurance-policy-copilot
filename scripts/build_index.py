import argparse
import json
from clause_assist.experiments import collection_name, load_experiment, run_manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--fixture", default="")
    parser.add_argument("--output", default="reports/runs/index")
    args = parser.parse_args()
    config = load_experiment(args.config)
    manifest = run_manifest(config, "build_index", args.output)
    print(json.dumps({
        "config_hash": manifest["config_hash"],
        "index_identity": collection_name("clause_assist", config),
        "status": "synthetic_stub",
    }, indent=2))
