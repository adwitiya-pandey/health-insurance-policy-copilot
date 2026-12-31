import argparse

from clause_assist.experiments import config_hash, load_experiment


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("config")
    args = parser.parse_args()
    config = load_experiment(args.config)
    print(config_hash(config))
