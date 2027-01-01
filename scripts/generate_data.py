from datetime import datetime, timedelta
from random import Random

import pandas as pd

from finlysai.config import (
    DATA_DIR,
    get_customer_config,
    initialize_directories,
)
from finlysai.database import (
    analytical_connection,
    initialize_databases,
)


def generate():
    config = get_customer_config()
    counts = config["dataset"]
    rng = Random(counts["seed"])
    as_of = datetime.fromisoformat(counts["as_of"])
    start = as_of - timedelta(days=364)

    customers = []
    accounts = []
    transactions = []
    settlements = []
    loans = []
    repayments = []
    risk_events = []
    historical_investigations = []
    fraud_truth = []
    reconciliation_truth = []
    credit_truth = []

    for i in range(counts["customers"]):
        customers.append(
            {
                "customer_id": f"CUS{i + 1:05d}",
                "customer_name": f"Synthetic Customer {i + 1}",
                "segment": rng.choice(["RETAIL", "PREMIUM", "SME"]),
                "city": rng.choice(["Mumbai", "Delhi", "Bengaluru", "Gaya", "Pune"]),
                "kyc_status": rng.choice(["VERIFIED", "VERIFIED", "PENDING"]),
                "registered_at": start - timedelta(days=rng.randint(30, 1000)),
            }
        )

    for i in range(counts["accounts"]):
        customer = customers[i % len(customers)]

        accounts.append(
            {
                "account_id": f"ACC{i + 1:06d}",
                "customer_id": customer["customer_id"],
                "account_type": rng.choice(["SAVINGS", "CURRENT"]),
                "opening_balance_paise": rng.randint(10000, 50000000),
                "currency": "INR",
                "status": "ACTIVE",
            }
        )

    for i in range(counts["transactions"]):
        account = rng.choice(accounts)
        eligible = i < counts["settlements"]

        amount = rng.randint(100, 5000000)

        timestamp = start + timedelta(seconds=rng.randint(0, 358 * 86400))

        status = (
            "SUCCESS"
            if eligible
            else rng.choices(
                ["SUCCESS", "FAILED", "PENDING"],
                weights=[86, 12, 2],
            )[0]
        )

        fee = amount * config["reconciliation"]["fee_bps"] // 10000 if eligible else 0

        transactions.append(
            {
                "transaction_id": f"TXN{i + 1:07d}",
                "account_id": account["account_id"],
                "customer_id": account["customer_id"],
                "payment_reference": f"PAY{i + 1:07d}",
                "merchant_id": f"MER{rng.randint(1, 250):04d}",
                "amount_paise": amount,
                "fee_paise": fee,
                "expected_settlement_paise": amount - fee if eligible else 0,
                "currency": "INR",
                "payment_method": rng.choice(config["payments"]["methods"]),
                "gateway": rng.choice(config["payments"]["gateways"]),
                "status": status,
                "transaction_type": "PAYMENT",
                "device_id": f"DEV{rng.randint(1, 1500):05d}",
                "new_device": rng.random() < 0.08,
                "latency_ms": rng.randint(50, 1800),
                "transaction_at": timestamp,
                "settlement_required": eligible,
                "settlement_due_at": timestamp
                + timedelta(hours=config["reconciliation"]["settlement_due_hours"])
                if eligible
                else None,
            }
        )

    fraud_start = counts["settlements"]
    fraud_accounts = rng.sample(accounts, 20)

    for group, account in enumerate(fraud_accounts):
        timestamp = as_of - timedelta(days=20, hours=group)

        amount = config["fraud"]["large_amount_paise"] + 5000000

        for offset in range(6):
            index = fraud_start + group * 6 + offset
            transaction = transactions[index]

            transaction.update(
                {
                    "account_id": account["account_id"],
                    "customer_id": account["customer_id"],
                    "payment_reference": (f"SYN{group:03d}{offset // 2:02d}"),
                    "merchant_id": "MER0001",
                    "amount_paise": amount,
                    "status": "SUCCESS",
                    "new_device": True,
                    "device_id": f"NEWDEV{group:04d}",
                    "transaction_at": timestamp + timedelta(minutes=offset),
                }
            )

            fraud_truth.append(
                {
                    "transaction_id": transaction["transaction_id"],
                    "label": 1,
                    "scenario": "INJECTED_SUSPICIOUS_CLUSTER",
                }
            )

    for i, transaction in enumerate(transactions[: counts["settlements"]]):
        transaction_id = transaction["transaction_id"]

        if i < 40:
            reconciliation_truth.append(
                {
                    "transaction_id": transaction_id,
                    "scenario": "MISSING_SETTLEMENT",
                }
            )
            continue

        expected = transaction["expected_settlement_paise"]
        actual = expected
        delay_hours = 24

        if 40 <= i < 80:
            actual += rng.randint(10000, 50000)

            reconciliation_truth.append(
                {
                    "transaction_id": transaction_id,
                    "scenario": "AMOUNT_MISMATCH",
                }
            )

        elif 80 <= i < 120:
            delay_hours = 72

            reconciliation_truth.append(
                {
                    "transaction_id": transaction_id,
                    "scenario": "DELAYED_SETTLEMENT",
                }
            )

        settlement = {
            "settlement_id": f"STL{len(settlements) + 1:07d}",
            "transaction_id": transaction_id,
            "gateway": transaction["gateway"],
            "amount_paise": actual,
            "currency": "INR",
            "status": "SETTLED",
            "settled_at": transaction["transaction_at"] + timedelta(hours=delay_hours),
        }

        settlements.append(settlement)

        if 120 <= i < 160:
            duplicate = settlement.copy()
            duplicate["settlement_id"] = f"STL{len(settlements) + 1:07d}"

            settlements.append(duplicate)

            reconciliation_truth.append(
                {
                    "transaction_id": transaction_id,
                    "scenario": "DUPLICATE_SETTLEMENT",
                }
            )

    for i in range(counts["loans"]):
        customer = rng.choice(customers)
        loan_id = f"LOAN{i + 1:05d}"
        principal = rng.randint(1000000, 100000000)
        installment = principal // 12
        total_paid = 0
        overdue_days = []
        missed = 0

        profile = rng.choices(
            ["REGULAR", "DELINQUENT", "PARTIAL"],
            weights=[75, 15, 10],
        )[0]

        for j in range(4):
            due_at = as_of - timedelta(days=120 - j * 30)

            if profile == "DELINQUENT":
                paid = 0 if j < 3 else installment
            elif profile == "PARTIAL":
                paid = installment // 2
            else:
                paid = installment

            if paid == installment:
                status = "PAID"
            elif paid == 0:
                status = "MISSED"
                missed += 1
            else:
                status = "PARTIAL"

            if paid < installment:
                overdue_days.append((as_of - due_at).days)

            total_paid += paid

            repayments.append(
                {
                    "repayment_id": f"REP{len(repayments) + 1:07d}",
                    "loan_id": loan_id,
                    "due_amount_paise": installment,
                    "paid_amount_paise": paid,
                    "due_at": due_at,
                    "paid_at": due_at if paid else None,
                    "status": status,
                }
            )

        dpd = max(overdue_days, default=0)
        outstanding = principal - total_paid

        loans.append(
            {
                "loan_id": loan_id,
                "customer_id": customer["customer_id"],
                "loan_type": rng.choice(["PERSONAL", "BUSINESS", "VEHICLE"]),
                "principal_paise": principal,
                "outstanding_paise": outstanding,
                "installment_paise": installment,
                "interest_rate_bps": rng.randint(900, 1800),
                "originated_at": as_of - timedelta(days=rng.randint(160, 300)),
                "maturity_at": as_of + timedelta(days=240),
                "status": "ACTIVE",
            }
        )

        credit_truth.append(
            {
                "loan_id": loan_id,
                "days_past_due": dpd,
                "missed_repayments": missed,
                "high_risk": int(dpd >= config["credit"]["high_risk_dpd"]),
            }
        )

    selected = rng.sample(
        transactions,
        counts["risk_events"],
    )

    for i, transaction in enumerate(selected):
        transaction["latency_ms"] = rng.randint(2500, 8000)

        risk_events.append(
            {
                "event_id": f"RSK{i + 1:06d}",
                "entity_id": transaction["transaction_id"],
                "event_type": "GATEWAY_LATENCY",
                "severity": rng.choice(["MEDIUM", "HIGH"]),
                "amount_paise": transaction["amount_paise"],
                "gateway": transaction["gateway"],
                "event_at": transaction["transaction_at"] + timedelta(minutes=1),
                "status": "DETECTED",
            }
        )

    for i, event in enumerate(risk_events[: counts["historical_cases"]]):
        historical_investigations.append(
            {
                "case_id": f"HIST{i + 1:05d}",
                "entity_id": event["entity_id"],
                "event_id": event["event_id"],
                "case_type": "OPERATIONAL",
                "severity": event["severity"],
                "assigned_team": "Operational Risk",
                "status": "RESOLVED",
                "created_at": event["event_at"] + timedelta(hours=1),
                "resolved_at": event["event_at"] + timedelta(hours=12),
            }
        )

    tables = {
        "customers": customers,
        "accounts": accounts,
        "transactions": transactions,
        "settlements": settlements,
        "loans": loans,
        "repayments": repayments,
        "risk_events": risk_events,
        "historical_investigations": historical_investigations,
    }

    truth = {
        "fraud": fraud_truth,
        "reconciliation": reconciliation_truth,
        "credit": credit_truth,
    }

    return tables, truth


def main():
    initialize_directories()
    initialize_databases()

    tables, truth = generate()

    with analytical_connection(read_only=False) as connection:
        connection.execute("BEGIN TRANSACTION")

        try:
            for name, records in tables.items():
                frame = pd.DataFrame(records)
                connection.register("input_frame", frame)

                try:
                    connection.execute(
                        f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM input_frame"
                    )
                finally:
                    connection.unregister("input_frame")

            connection.execute("COMMIT")

        except BaseException:
            connection.execute("ROLLBACK")
            raise

    print("=" * 60)
    print("MINDBANK SYNTHETIC DATASET")
    print("=" * 60)

    for name, records in tables.items():
        frame = pd.DataFrame(records)
        frame.to_csv(
            DATA_DIR / "synthetic" / f"{name}.csv",
            index=False,
        )

        print(f"{name:<30} {len(frame):>8,}")

    print("-" * 60)
    print(f"Total records: {sum(map(len, tables.values())):,}")

    for name, records in truth.items():
        pd.DataFrame(records).to_csv(
            DATA_DIR / "ground_truth" / f"{name}.csv",
            index=False,
        )

        print(f"Ground truth {name}: {len(records):,}")

    print("MindBank dataset generation successful")


if __name__ == "__main__":
    main()
