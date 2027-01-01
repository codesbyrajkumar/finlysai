import json

from finlysai.engines.credit import credit_report
from finlysai.engines.financial import financial_summary
from finlysai.engines.fraud import fraud_report
from finlysai.engines.operational import operational_report
from finlysai.engines.reconciliation import reconciliation_report


def main():
    engines = {
        "financial": financial_summary,
        "reconciliation": reconciliation_report,
        "fraud": fraud_report,
        "credit": credit_report,
        "operational": operational_report,
    }

    for name, engine in engines.items():
        result = engine()

        summary = {key: value for key, value in result.items() if key != "findings"}

        print("=" * 60)
        print(name.upper())
        print("=" * 60)
        print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
