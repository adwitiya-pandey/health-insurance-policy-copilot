from clause_assist.experiments import list_components


if __name__ == "__main__":
    import json

    print(json.dumps(list_components(), indent=2))
