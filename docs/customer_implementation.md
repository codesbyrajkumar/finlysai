# MindBank Customer Implementation

## Customer Context

MindBank is a fictional digital banking customer used to demonstrate
forward-deployed engineering and financial workflow automation.

## Business Requirements

- Reduce manual reconciliation analysis.
- Prioritize suspicious payment investigations.
- Monitor delinquent loan exposure.
- Retrieve internal policy evidence.
- Enforce human approval before case creation.
- Maintain persistent operational audit records.

## Implementation

The customer configuration defines financial thresholds, allowed actions,
risk scoring rules, SQL restrictions, approval expiration and workflow limits.

Deterministic financial engines perform all monetary calculations.
AI agents retrieve and interpret verified evidence using LangChain,
LangGraph and a multi-provider LLM gateway.

## Acceptance Criteria

| Requirement | Verification |
|---|---|
| Financial calculations | Integer-paise arithmetic and integrity tests |
| Reconciliation | Recovery of injected settlement exceptions |
| Fraud monitoring | Injected-pattern detection evaluation |
| Credit risk | Delinquency ground-truth comparison |
| Policy retrieval | Hit rate and reciprocal rank evaluation |
| SQL security | Read-only execution and blocked-query tests |
| Approval enforcement | Authorization and expiration tests |
| Duplicate prevention | Idempotency and atomic rollback tests |
| Persistent workflows | SQLite checkpoint recovery tests |

## Deployment

Single-user CPU-only execution using FastAPI and Streamlit.
Docker configuration is available for optional containerized deployment.

## Limitations

The implementation uses synthetic data and fictional policies.
It does not connect to actual financial institutions or execute money transfers.
Risk scores are heuristic investigation priorities rather than calibrated
probabilities.

Production deployment would require authenticated identities, role-based access,
stronger isolation, independent model validation, monitoring, and
multi-worker coordination.
