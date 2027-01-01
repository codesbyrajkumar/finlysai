import json
import platform
import resource
from pathlib import Path
from statistics import median
from time import perf_counter

import numpy as np
import pandas as pd

from finlysai.engines.credit import credit_report
from finlysai.engines.financial import financial_summary
from finlysai.engines.fraud import fraud_report
from finlysai.engines.operational import operational_report
from finlysai.engines.reconciliation import reconciliation_report
from finlysai.rag.retrieval import retrieve_policies
from finlysai.sql.executor import execute_sql


def main():
    reports = Path("reports")
    reports.mkdir(exist_ok=True)

    tasks = {
        "financial_engine": financial_summary,
        "reconciliation_engine": reconciliation_report,
        "fraud_engine": fraud_report,
        "credit_engine": credit_report,
        "operational_engine": operational_report,
        "sql_query": lambda: execute_sql("SELECT COUNT(*) AS total FROM transactions"),
        "policy_retrieval": lambda: retrieve_policies(
            "Human approval expiration policy"
        ),
    }

    benchmarks = []

    for name, task in tasks.items():
        task()
        samples = []

        for _ in range(10):
            started = perf_counter()
            task()

            samples.append((perf_counter() - started) * 1000)

        result = {
            "component": name,
            "runs": len(samples),
            "median_ms": round(median(samples), 3),
            "p95_ms": round(float(np.percentile(samples, 95)), 3),
            "min_ms": round(min(samples), 3),
            "max_ms": round(max(samples), 3),
        }

        benchmarks.append(result)

        print(f"{name:<28} median={result['median_ms']:>10.3f} ms")

    pd.DataFrame(benchmarks).to_csv(
        reports / "performance_benchmark.csv",
        index=False,
    )

    environment = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "peak_process_memory_mib": round(
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
            2,
        ),
        "gpu_required": False,
    }

    (reports / "benchmark_environment.json").write_text(
        json.dumps(environment, indent=2),
        encoding="utf-8",
    )

    print(json.dumps(environment, indent=2))


if __name__ == "__main__":
    main()
