import json

from finlysai.workflows.runner import start_workflow


def main():
    queries = [
        (
            "Give me a financial summary of MindBank.",
            "financial",
        ),
        (
            "Show MindBank settlement reconciliation exceptions.",
            "reconciliation",
        ),
        (
            "Show high and critical credit risk loans.",
            "risk",
        ),
        (
            "What is the human approval expiration policy?",
            "compliance",
        ),
    ]

    for query, mode in queries:
        print("=" * 60)
        print("QUERY:", query)

        result = start_workflow(query, mode)

        summary = {
            key: value
            for key, value in result.items()
            if key not in {"data", "policies"}
        }

        print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
