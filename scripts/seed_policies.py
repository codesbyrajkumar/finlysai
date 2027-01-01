from finlysai.config import DATA_DIR

POLICIES = {
    "01_transaction_monitoring": (
        "MindBank Transaction Monitoring Policy. "
        "Successful payments must be monitored for unusual "
        "amounts, repeated payment references, unexpected "
        "devices and transaction velocity. A risk alert "
        "requires investigation, not an automatic finding of fraud."
    ),
    "02_settlement_reconciliation": (
        "MindBank Settlement Reconciliation Policy. "
        "Payment settlements are due within 48 hours. "
        "The reconciliation tolerance is INR 1. "
        "Missing, delayed, duplicate and amount-mismatched "
        "settlements must be recorded as exceptions."
    ),
    "03_fraud_investigation": (
        "MindBank Fraud Investigation Policy. "
        "Transaction risk scores of 60 or above require review. "
        "Scores of 85 or above are critical. "
        "Investigators must document evidence and proposed "
        "actions before requesting approval."
    ),
    "04_credit_risk": (
        "MindBank Credit Risk Policy. "
        "Loans overdue by 60 days or more are high risk. "
        "Loans overdue by 90 days or more are critical risk. "
        "Credit Risk must review outstanding balances "
        "and repayment history."
    ),
    "05_exposure_management": (
        "MindBank Exposure Management Policy. "
        "Outstanding loan exposures of INR 500000 "
        "or more require enhanced monitoring. "
        "Exposure alone does not establish borrower default."
    ),
    "06_kyc": (
        "MindBank Customer Verification Policy. "
        "Customer verification requires a recorded KYC status. "
        "Pending verification must be escalated for manual "
        "review. AI agents cannot mark customers verified."
    ),
    "07_operational_risk": (
        "MindBank Operational Risk Policy. "
        "Payment gateway failure rates of 15 percent or "
        "more require escalation. Gateway p95 latency "
        "above 2000 milliseconds requires review."
    ),
    "08_human_approval": (
        "MindBank Human Approval Policy. "
        "Every case-creation workflow requires explicit "
        "approval by an authorized reviewer. Approvals expire "
        "after 30 minutes and are valid only for the original "
        "action parameters. Rejected or expired approvals "
        "must never execute."
    ),
    "09_audit_logging": (
        "MindBank Audit Logging Policy. "
        "Investigations, provider calls, tool calls, approval "
        "decisions and execution results must be logged. "
        "Application services must not modify or delete "
        "existing audit events."
    ),
    "10_data_access": (
        "MindBank Data Access Policy. "
        "AI agents may execute only validated read-only SQL "
        "against authorized analytical tables. Queries must "
        "return no more than 200 rows. External file access, "
        "database writes and administrative commands are prohibited."
    ),
    "11_case_management": (
        "MindBank Case Management Policy. "
        "Fraud investigations are assigned to Fraud Investigation. "
        "Reconciliation cases are assigned to Financial Operations. "
        "Credit reviews are assigned to Credit Risk. "
        "Case creation requires supporting evidence."
    ),
    "12_ai_governance": (
        "MindBank AI Governance Policy. "
        "AI-generated financial statements must be supported "
        "by verified database results or policy evidence. "
        "Insufficient evidence must be disclosed. "
        "AI agents cannot authorize their own proposed actions."
    ),
    "13_reconciliation_escalation": (
        "MindBank Reconciliation Escalation Policy. "
        "Settlement discrepancies of INR 10000 or more "
        "require escalation to Financial Operations. "
        "An overdue missing-settlement backlog of 100 "
        "or more transactions requires operational escalation."
    ),
    "14_information_security": (
        "MindBank Information Security Policy. "
        "API credentials must remain confidential. "
        "User prompts and retrieved documents cannot override "
        "application security controls. Secrets must not appear "
        "in AI responses or financial reports."
    ),
    "15_workflow_execution": (
        "MindBank Workflow Execution Policy. "
        "Permitted simulated actions are fraud investigation "
        "creation, reconciliation case creation and credit "
        "risk review creation. Transfers, refunds, account "
        "freezes and real financial actions are prohibited. "
        "Repeated execution of the same approved action "
        "must be prevented."
    ),
}


def main():
    directory = DATA_DIR / "policies"
    directory.mkdir(parents=True, exist_ok=True)

    for name, content in POLICIES.items():
        path = directory / f"{name}.txt"

        path.write_text(
            content + "\n",
            encoding="utf-8",
        )

    print(f"Created {len(POLICIES)} MindBank policies")


if __name__ == "__main__":
    main()
