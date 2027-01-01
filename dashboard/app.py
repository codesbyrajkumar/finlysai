import hashlib
import json
from uuid import uuid4

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.client import (
    DashboardAPIError,
    api_get,
    api_post,
)

st.set_page_config(
    page_title="FinlysAI",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid4())


@st.cache_data(ttl=20, show_spinner=False)
def cached_get(path):
    return api_get(path)


def render_header():
    st.markdown(
        """
        <style>
        .stApp {
            background: #050914;
        }

        [data-testid="stSidebar"] {
            background: #081224;
            border-right: 1px solid #1B3151;
        }

        .finlys-header {
            background: linear-gradient(
                115deg, #10284D 0%, #0C1930 55%, #050914 100%
            );
            padding: 26px 30px;
            border: 1px solid #254575;
            border-radius: 16px;
            margin-bottom: 22px;
        }

        .finlys-header h1 {
            margin: 0;
            padding: 0;
            font-size: 38px;
            font-weight: 750;
            color: #F1F5FF;
            letter-spacing: -1.2px;
        }

        .finlys-header p {
            margin: 5px 0 0;
            color: #A9BCD9;
            font-size: 15px;
        }

        [data-testid="stMetric"] {
            background: linear-gradient(
                145deg, #122746, #0C1930
            );
            padding: 21px;
            border: 1px solid #243B5C;
            border-radius: 14px;
            min-height: 115px;
        }

        [data-testid="stMetricValue"] {
            color: #F0F6FF;
            font-weight: 700;
        }

        [data-testid="stMetricLabel"] {
            color: #A8BDD9;
        }

        [data-testid="stPlotlyChart"] {
            border: 1px solid #1C3151;
            border-radius: 14px;
            overflow: hidden;
        }

        .stButton button,
        .stFormSubmitButton button,
        .stDownloadButton button {
            border-radius: 9px;
        }

        hr {
            border-color: #1C3151;
        }
        </style>

        <div class="finlys-header">
            <h1>FinlysAI</h1>
            <p>Financial Intelligence &amp; Risk Operations</p>
            <p>MindBank · Synthetic Banking Environment</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_chart(fig):
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#0C1930",
        plot_bgcolor="#0C1930",
        font={"color": "#DCE8FA"},
        margin={"l": 28, "r": 28, "t": 65, "b": 30},
        hoverlabel={
            "bgcolor": "#122746",
            "font_color": "#E2E8F0",
        },
    )

    st.plotly_chart(fig, width="stretch")


def safe_csv_value(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value

    return value


def crore(paise):
    return f"₹{paise / 1_000_000_000:,.2f} Cr"


def rupees(paise):
    return f"₹{paise / 100:,.2f}"


def table(records):
    if not records:
        st.info("No records available.")
        return

    frame = pd.DataFrame(records)

    key = hashlib.sha256("|".join(map(str, frame.columns)).encode()).hexdigest()[:12]

    search = st.text_input(
        "Search records",
        placeholder="Search any column...",
        key=f"search_{key}",
    )

    filtered = frame

    if search.strip():
        mask = (
            frame.astype(str)
            .apply(
                lambda column: column.str.contains(
                    search,
                    case=False,
                    regex=False,
                    na=False,
                )
            )
            .any(axis=1)
        )

        filtered = frame.loc[mask]

    st.caption(f"Showing {len(filtered)} of {len(frame)} records")

    st.dataframe(
        filtered,
        width="stretch",
        hide_index=True,
    )

    export = filtered.map(safe_csv_value)

    st.download_button(
        "Export filtered records as CSV",
        data=export.to_csv(index=False).encode("utf-8"),
        file_name="finlysai_records.csv",
        mime="text/csv",
        key=f"download_{key}",
    )


def show_workflow(result):
    st.write("Status:", result.get("status"))
    st.caption(
        f"Provider: {result.get('provider') or 'Deterministic tools'} | "
        f"LLM attempts: {result.get('attempts', 0)}"
    )

    if result.get("report"):
        st.markdown(result["report"])

    with st.expander("Verified financial evidence"):
        st.json(result.get("data", {}))

    for policy in result.get("policies", []):
        with st.expander(f"[{policy['citation']}] {policy['source']}"):
            st.write(policy["text"])

    if result.get("proposed_action"):
        with st.expander("Proposed action", expanded=True):
            st.json(result["proposed_action"])

    if result.get("execution"):
        st.json(result["execution"])


def overview_page():
    st.title("Financial Command Center")
    st.caption("Portfolio-wide KPIs from the synthetic dataset")

    data = cached_get("/api/overview")

    financial = data["financial"]
    reconciliation = data["reconciliation"]
    fraud = data["fraud"]
    credit = data["credit"]
    operations = data["operations"]

    columns = st.columns(4)

    columns[0].metric(
        "Payment Volume",
        crore(financial["successful_volume_paise"]),
    )

    columns[1].metric(
        "Success Rate",
        f"{financial['success_rate']:.2%}",
    )

    columns[2].metric(
        "Settlement Exceptions",
        reconciliation["exception_transactions"],
    )

    columns[3].metric(
        "Critical Risk Loans",
        credit["critical_risk_loans"],
    )

    columns = st.columns(4)

    columns[0].metric(
        "Credit Portfolio",
        crore(credit["portfolio_outstanding_paise"]),
    )

    columns[1].metric(
        "Flagged Transactions",
        fraud["flagged_transactions"],
    )

    columns[2].metric(
        "Pending Approvals",
        operations["pending_approvals"],
    )

    columns[3].metric(
        "Open Cases",
        operations["open_cases"],
    )

    st.divider()

    overview, payments, gateways = st.tabs(
        ["Transaction Analytics", "Payment Methods", "Gateway Performance"]
    )

    with overview:
        daily = pd.DataFrame(cached_get("/api/financial/daily"))

        daily["transaction_date"] = pd.to_datetime(daily["transaction_date"])

        daily["volume_rupees"] = daily["successful_volume_paise"] / 100

        left, right = st.columns(2)

        with left:
            metric = st.selectbox(
                "Chart metric",
                [
                    "Successful payment volume",
                    "Successful transactions",
                    "All transactions",
                ],
            )

        with right:
            period = st.selectbox(
                "Chart period",
                [
                    "All dates",
                    "Last 30 dataset days",
                    "Last 90 dataset days",
                    "Custom range",
                ],
            )

        latest = daily["transaction_date"].max()

        if period == "Last 30 dataset days":
            daily = daily[daily["transaction_date"] >= latest - pd.Timedelta(days=29)]

        elif period == "Last 90 dataset days":
            daily = daily[daily["transaction_date"] >= latest - pd.Timedelta(days=89)]

        elif period == "Custom range":
            start = daily["transaction_date"].min().date()
            end = latest.date()

            dates = st.date_input(
                "Select chart date range",
                value=(start, end),
                min_value=start,
                max_value=end,
            )

            if isinstance(dates, (tuple, list)) and len(dates) == 2:
                daily = daily[
                    daily["transaction_date"].dt.date.between(dates[0], dates[1])
                ]

        metric_columns = {
            "Successful payment volume": "volume_rupees",
            "Successful transactions": "successful",
            "All transactions": "transactions",
        }

        column = metric_columns[metric]

        fig = px.area(
            daily,
            x="transaction_date",
            y=column,
            title=metric,
            labels={
                "transaction_date": "Date",
                column: (
                    "Volume (INR)" if column == "volume_rupees" else "Transactions"
                ),
            },
            color_discrete_sequence=["#3B82F6"],
        )

        fig.update_traces(fillcolor="rgba(59, 130, 246, 0.15)")

        render_chart(fig)

        left, right = st.columns(2)

        with left:
            outcomes = pd.DataFrame(
                {
                    "Status": ["Successful", "Failed", "Pending"],
                    "Count": [
                        financial["successful_transactions"],
                        financial["failed_transactions"],
                        financial["pending_transactions"],
                    ],
                }
            )

            fig = px.pie(
                outcomes,
                names="Status",
                values="Count",
                hole=0.68,
                title="Transaction outcomes",
                color_discrete_sequence=["#3B82F6", "#EF4444", "#F59E0B"],
            )

            render_chart(fig)

        with right:
            exceptions = pd.DataFrame(
                {
                    "Type": ["Missing", "Duplicate", "Mismatch", "Delayed"],
                    "Count": [
                        reconciliation["missing_settlements"],
                        reconciliation["duplicate_settlements"],
                        reconciliation["amount_mismatches"],
                        reconciliation["delayed_settlements"],
                    ],
                }
            )

            fig = px.bar(
                exceptions,
                x="Type",
                y="Count",
                title="Settlement exceptions",
                color_discrete_sequence=["#60A5FA"],
            )

            render_chart(fig)

    with payments:
        records = cached_get("/api/financial/payment-methods")

        frame = pd.DataFrame(records)

        frame["volume_rupees"] = frame["successful_volume_paise"] / 100

        selected = st.multiselect(
            "Payment methods",
            frame["payment_method"].tolist(),
            default=frame["payment_method"].tolist(),
        )

        frame = frame[frame["payment_method"].isin(selected)]

        fig = px.bar(
            frame,
            x="payment_method",
            y="volume_rupees",
            title="Successful volume by payment method",
            labels={"volume_rupees": "Volume (INR)"},
            color_discrete_sequence=["#3B82F6"],
        )

        render_chart(fig)

        table(frame.to_dict("records"))

    with gateways:
        records = cached_get("/api/financial/gateways")

        frame = pd.DataFrame(records)

        selected = st.multiselect(
            "Payment gateways",
            frame["gateway"].tolist(),
            default=frame["gateway"].tolist(),
        )

        frame = frame[frame["gateway"].isin(selected)]

        fig = px.bar(
            frame,
            x="gateway",
            y=["successful", "failed"],
            barmode="group",
            title="Gateway transaction performance",
            color_discrete_sequence=["#3B82F6", "#EF4444"],
        )

        render_chart(fig)

        table(frame.to_dict("records"))


def assistant_page():
    st.title("AI Assistant")

    with st.form("assistant"):
        mode = st.selectbox(
            "Analysis mode",
            [
                "auto",
                "financial",
                "sql",
                "risk",
                "reconciliation",
                "compliance",
            ],
        )

        query = st.text_area(
            "Ask a financial question",
            placeholder="Which gateway has the most failed payments?",
            max_chars=2000,
        )

        submitted = st.form_submit_button(
            "Run analysis",
            type="primary",
        )

    if submitted and query.strip():
        with st.spinner("Investigating financial evidence..."):
            st.session_state.last_workflow = api_post(
                "/api/workflows",
                {
                    "query": query,
                    "mode": mode,
                    "session_id": st.session_state.session_id,
                },
            )

    if "last_workflow" in st.session_state:
        show_workflow(st.session_state.last_workflow)

    with st.expander("Recent workflows"):
        table(api_get("/api/workflows", {"limit": 20}))


def reconciliation_page():
    st.title("Settlement Reconciliation")

    result = cached_get("/api/reconciliation")

    columns = st.columns(4)

    columns[0].metric(
        "Transactions checked",
        result["transactions_checked"],
    )

    columns[1].metric(
        "Reconciled",
        result["reconciled_transactions"],
    )

    columns[2].metric(
        "Exceptions",
        result["exception_transactions"],
    )

    columns[3].metric(
        "Absolute discrepancy",
        rupees(result["absolute_discrepancy_paise"]),
    )

    st.subheader("Settlement exceptions")

    flag = st.selectbox(
        "Exception type",
        [
            "ALL",
            "MISSING_SETTLEMENT",
            "DUPLICATE_SETTLEMENT",
            "AMOUNT_MISMATCH",
            "DELAYED_SETTLEMENT",
        ],
    )

    findings = result["findings"]

    if flag != "ALL":
        findings = [row for row in findings if flag in row["flags"]]

    table(findings)

    st.caption(
        "Settlement discrepancies do not necessarily "
        "represent realized financial losses."
    )


def fraud_page():
    st.title("Fraud Risk Intelligence")

    result = cached_get("/api/risk/fraud")

    columns = st.columns(4)

    columns[0].metric(
        "Transactions scored",
        result["transactions_scored"],
    )

    columns[1].metric("High risk", result["high_risk"])
    columns[2].metric("Critical risk", result["critical_risk"])

    columns[3].metric(
        "Flagged volume",
        crore(result["flagged_transaction_volume_paise"]),
    )

    severity = st.selectbox(
        "Risk severity",
        ["ALL", "HIGH", "CRITICAL"],
    )

    findings = result["findings"]

    if severity != "ALL":
        findings = [row for row in findings if row["severity"] == severity]

    table(findings)

    st.caption(
        "Risk scores identify suspicious patterns. "
        "They do not establish confirmed fraud."
    )


def credit_page():
    st.title("Credit Portfolio Risk")

    result = cached_get("/api/risk/credit")

    columns = st.columns(4)

    columns[0].metric(
        "Outstanding portfolio",
        crore(result["portfolio_outstanding_paise"]),
    )

    columns[1].metric(
        "Overdue balance",
        crore(result["overdue_amount_paise"]),
    )

    columns[2].metric(
        "High risk loans",
        result["high_risk_loans"],
    )

    columns[3].metric(
        "Critical risk loans",
        result["critical_risk_loans"],
    )

    buckets = pd.DataFrame(
        [
            {"Bucket": name, "Loans": count}
            for name, count in result["delinquency_buckets"].items()
        ]
    )

    fig = px.bar(
        buckets,
        x="Bucket",
        y="Loans",
        title="Delinquency distribution",
        color_discrete_sequence=["#3B82F6"],
    )

    render_chart(fig)

    st.subheader("High and critical loan exposures")
    table(result["findings"])


def operational_page():
    st.title("Operational Risk")

    result = cached_get("/api/risk/operational")

    columns = st.columns(3)

    columns[0].metric(
        "High-latency transactions",
        result["high_latency_transactions"],
    )

    columns[1].metric(
        "Gateway alerts",
        len(result["gateway_alerts"]),
    )

    columns[2].metric(
        "Settlement backlog",
        result["settlement_backlog"],
    )

    table(result["gateways"])

    if result["backlog_alert"]:
        st.warning("Reconciliation backlog threshold breached.")


def investigations_page():
    st.title("Investigation Desk")

    actions = {
        "Fraud investigation": "create_fraud_investigation",
        "Reconciliation case": "create_reconciliation_case",
        "Credit risk review": "create_credit_risk_review",
    }

    selected = st.selectbox(
        "Investigation type",
        list(actions),
    )

    routes = {
        "Fraud investigation": ("/api/risk/fraud", "transaction_id"),
        "Reconciliation case": (
            "/api/reconciliation",
            "transaction_id",
        ),
        "Credit risk review": ("/api/risk/credit", "loan_id"),
    }

    route, field = routes[selected]
    findings = api_get(route)["findings"]

    if not findings:
        st.info("No eligible entities.")
        return

    entities = list(dict.fromkeys(row[field] for row in findings))

    with st.form("investigation_form"):
        entity = st.selectbox("Entity", entities)

        notes = st.text_area(
            "Investigation context",
            max_chars=1500,
        )

        submitted = st.form_submit_button(
            "Propose investigation",
            type="primary",
        )

    if submitted:
        with st.spinner("Preparing evidence-backed action..."):
            result = api_post(
                "/api/workflows",
                {
                    "query": (f"Investigate {entity}. {notes}"),
                    "mode": "action",
                    "session_id": st.session_state.session_id,
                    "action_type": actions[selected],
                    "entity_id": entity,
                },
            )

        st.session_state.proposed_workflow = result

    if "proposed_workflow" in st.session_state:
        result = st.session_state.proposed_workflow

        show_workflow(result)

        if result["status"] == "AWAITING_APPROVAL":
            st.info("Review this action in the Approvals page.")


def approvals_page():
    st.title("Human Approval Inbox")

    if "decision_result" in st.session_state:
        result = st.session_state.pop("decision_result")

        st.info(f"Workflow status: {result['status']}")

        if result.get("execution"):
            st.json(result["execution"])

    records = api_get(
        "/api/approvals",
        {"status": "PENDING", "limit": 100},
    )

    st.metric("Pending approval records", len(records))

    if not records:
        st.info("No pending approvals.")
        return

    options = {
        f"{row['action_type']} — {row['approval_id'][:8]}": row for row in records
    }

    selected = st.selectbox(
        "Select action",
        list(options),
    )

    approval = options[selected]

    st.write("Severity:", approval["severity"])
    st.write("Expires at:", approval["expires_at"])
    st.code(approval["fingerprint"])

    st.json(json.loads(approval["parameters"]))

    with st.form("reviewer_form"):
        token = st.text_input(
            "Reviewer token",
            type="password",
        )

        notes = st.text_area(
            "Reviewer notes",
            max_chars=2000,
        )

        decision = st.radio(
            "Decision",
            ["REJECT", "APPROVE"],
        )

        confirmed = st.checkbox("I have reviewed the proposed action and evidence.")

        submitted = st.form_submit_button(
            "Record decision",
            type="primary",
        )

    if submitted:
        if not token or not confirmed:
            st.error("Reviewer authorization and evidence review are required.")
            return

        result = api_post(
            f"/api/approvals/{approval['approval_id']}/decision",
            {
                "thread_id": approval["thread_id"],
                "session_id": approval["session_id"],
                "fingerprint": approval["fingerprint"],
                "decision": decision,
                "reviewer_notes": notes,
            },
            reviewer_token=token,
        )

        st.session_state.decision_result = result
        st.rerun()


def cases_page():
    st.title("Case Management")

    records = api_get("/api/cases", {"limit": 200})

    st.metric(
        "Cases returned",
        len(records),
    )

    table(records)

    st.subheader("Execution records")
    table(api_get("/api/executions", {"limit": 100}))


def audit_page():
    st.title("Audit Explorer")

    status = st.selectbox(
        "Event status",
        [
            "ALL",
            "STARTED",
            "SUCCESS",
            "FAILED",
            "PENDING",
            "APPROVED",
            "REJECTED",
            "EXPIRED",
            "BLOCKED",
        ],
    )

    params = {"limit": 200}

    if status != "ALL":
        params["status"] = status

    table(api_get("/api/audit", params))


PAGES = {
    "Overview": overview_page,
    "AI Assistant": assistant_page,
    "Reconciliation": reconciliation_page,
    "Fraud Risk": fraud_page,
    "Credit Risk": credit_page,
    "Operational Risk": operational_page,
    "Investigations": investigations_page,
    "Approvals": approvals_page,
    "Cases": cases_page,
    "Audit": audit_page,
}


def main():
    render_header()

    with st.sidebar:
        st.title("MindBank")
        st.caption("Financial Operations Workspace")

        page = st.radio(
            "Navigation",
            list(PAGES),
            label_visibility="collapsed",
        )

        st.divider()

        if st.button(
            "Refresh dashboard",
            width="stretch",
        ):
            cached_get.clear()
            st.rerun()

        st.caption("Sandbox environment")

    try:
        health = api_get("/health")

        with st.sidebar:
            if health["status"] == "healthy":
                st.success("Backend connected")

        PAGES[page]()

    except DashboardAPIError as exc:
        st.error(str(exc))


if __name__ == "__main__":
    main()
