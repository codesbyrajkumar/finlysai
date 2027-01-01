# FinlysAI

### Agentic Financial Operations & Risk Intelligence Platform

FinlysAI is a CPU-friendly enterprise AI demonstration combining
financial intelligence, agentic RAG, multi-agent orchestration and
human-controlled business workflow automation.

The platform is implemented for MindBank, a fictional digital banking
customer, using reproducible synthetic financial data.

## Key Features

- Five specialized agents with LangGraph orchestration
- Gemini, Groq and OpenRouter inference with automatic fallback
- Financial analytics and settlement reconciliation
- Explainable fraud risk scoring
- Credit exposure and delinquency monitoring
- Operational risk intelligence
- Policy RAG using MiniLM ONNX and ChromaDB
- SQLGlot-validated read-only text-to-SQL
- Persistent SQLite workflow checkpoints
- Human-in-the-loop approval
- Atomic simulated case creation and execution idempotency
- Persistent application-level audit records
- FastAPI REST backend
- Interactive dark-themed Streamlit dashboard

## Architecture

```mermaid
flowchart TD
    A[Streamlit Dashboard] --> B[FastAPI]
    B --> C[LangGraph Router]
    C --> D[Financial Agent]
    C --> E[Risk Agent]
    D --> F[Compliance Agent]
    E --> F
    C --> F
    D --> G[DuckDB and SQLGlot]
    E --> G
    F --> H[ChromaDB and MiniLM ONNX]
    F --> I[Investigation Agent]
    I --> J[LLM Gateway]
    J --> K[Gemini]
    J --> L[Groq]
    J --> M[OpenRouter]
    I --> N[Human Approval]
    N --> O[Execution Agent]
    O --> P[SQLite Cases and Audit]
    C --> Q[Persistent Checkpoints]
```

## Synthetic Dataset

| Dataset | Records |
|---|---:|
| Customers | 1,000 |
| Accounts | 2,000 |
| Transactions | 10,000 |
| Settlements | 5,000 |
| Loans | 500 |
| Repayments | 2,000 |
| Risk events | 300 |
| Historical investigations | 100 |
| Total | 20,900 |

## Reference Financial Results

The following values were observed on the seed-42 synthetic dataset.

| Metric | Result |
|---|---:|
| Successful payments | 9,334 |
| Payment success rate | 93.34% |
| Successful payment volume | INR 249,341,627.21 |
| Settlement exceptions | 160 |
| Reconciliation rate | 96.8% |
| High-risk transactions | 74 |
| Critical-risk transactions | 23 |
| Critical-risk loans | 113 |
| Outstanding credit portfolio | INR 176,583,557.00 |
| High-risk credit exposure ratio | 27.62% |

Fraud flags represent suspicious synthetic patterns rather than confirmed fraud.

## Technology Stack

Python, LangChain, LangGraph, Gemini, Groq, OpenRouter,
MiniLM ONNX, ChromaDB, DuckDB, SQLite, SQLGlot, FastAPI,
Streamlit, Plotly, Pydantic, Pytest, Ruff and uv.

## Quick Start

Requirements: Python 3.12, uv, Git and curl.

```bash
git clone https://github.com/codesbyrajkumar/finlysai.git
cd finlysai
bash scripts/bootstrap.sh
```

Configure the available free-tier provider credentials and model IDs in `.env`.

Set a private reviewer token in `.env` before testing simulated approvals.

Generate one with:

```bash
uv run python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Do not commit the token or API credentials.

### Backend

```bash
uv run uvicorn finlysai.api.main:app --host 127.0.0.1 --port 8000 --workers 1
```

API documentation: http://localhost:8000/docs

### Dashboard

```bash
uv run python -m streamlit run dashboard/app.py --server.address 127.0.0.1 --server.port 8501
```

Dashboard: http://localhost:8501

## Example Questions

- How many successful transactions were recorded?
- Which gateway has the highest failure rate?
- Investigate settlement reconciliation exceptions.
- Which loans are at critical credit risk?
- What is the approval expiration policy?

## Human Approval Workflow

1. An agent proposes a simulated investigation.
2. The action and SHA-256 fingerprint are persisted.
3. LangGraph pauses at an approval interrupt.
4. An authorized reviewer approves or rejects the proposal.
5. The application verifies the stored approval and expiration.
6. An approved action atomically creates a simulated case.
7. The result and audit record are persisted.

## Testing and Evaluation

```bash
uv run python -m pytest -q
uv run python -m evaluation.runner
uv run python -m evaluation.benchmark
```

Generated reports:

- [Evaluation results](reports/evaluation_results.csv)
- [Evaluation summary](reports/evaluation_summary.json)
- [Performance benchmark](reports/performance_benchmark.csv)
- [Benchmark environment](reports/benchmark_environment.json)

Evaluation includes synthetic fraud pattern recall, reconciliation,
credit risk, SQL safety and policy retrieval.

The reports do not represent independent real-world model validation.

## Docker

Optional local containerized execution, after initializing the data:

```bash
docker compose up --build
```

## Customer Implementation

See [MindBank customer implementation](docs/customer_implementation.md)
for the fictional customer's requirements, integration design and acceptance criteria.

## Security and Limitations

FinlysAI is a single-user synthetic-data portfolio demonstration.

The application supports read-only SQL, scoped tool access, action fingerprints,
reviewer authorization, execution idempotency and persistent audit records.

It is not a production banking platform. API read endpoints are designed
for localhost use. Production authentication, distributed execution, complete
financial accounting, independently validated risk models and regulatory
compliance certification remain outside the scope.

No real money or external banking systems are involved.

## Author

Raj Kumar

- GitHub: https://github.com/codesbyrajkumar
- LinkedIn: https://www.linkedin.com/in/raj-kumar15/

## Dashboard Screenshots

### Approval

![Approval](docs/screenshots/approval.png)

### Assistant

![Assistant](docs/screenshots/assistant.png)

### Cases

![Cases](docs/screenshots/cases.png)

### Fraud

![Fraud](docs/screenshots/fraud.png)

### Overview

![Overview](docs/screenshots/overview.png)

### Reconciliation

![Reconciliation](docs/screenshots/reconciliation.png)
