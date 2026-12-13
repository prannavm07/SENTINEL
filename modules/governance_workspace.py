
import streamlit as st
import pandas as pd
import plotly.express as px

from components.ui import metric_card

from database.governance_queries import (
    CRITERIA,
    get_models,
    update_model_version,
    get_readiness,
    save_readiness,
    get_governance_summary,
    get_audit_events
)


# ==========================================
# DESIGN CONSTANTS
# ==========================================

BLUE = "#38BDF8"
GREEN = "#4ADE80"
AMBER = "#FBBF24"
RED = "#F87171"
PURPLE = "#A78BFA"


# ==========================================
# REUSABLE COMPONENTS
# ==========================================

def show_kpis(items):

    columns = st.columns(len(items))

    for column, item in zip(columns, items):

        with column:
            metric_card(*item)


def show_chart(fig, key):

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#0B1120",
        plot_bgcolor="#151F30",
        font=dict(color="#CBD5E1"),
        margin=dict(l=20, r=20, t=30, b=40),
        height=350
    )

    st.plotly_chart(
        fig,
        theme=None,
        width="stretch",
        key=key
    )


def show_message():

    message = st.session_state.pop(
        "governance_message",
        None
    )

    if message:
        st.success(message)


def save_message(message):

    st.session_state["governance_message"] = message

    st.rerun()


# ==========================================
# PAGE 1 - MODEL REGISTRY
# ==========================================

def render_model_registry():

    st.title("Model Registry")

    st.caption(
        "AI model inventory, configuration management "
        "and version governance."
    )

    show_message()

    models = get_models()

    st.divider()

    if not models:

        st.info("No AI agent profiles registered.")

        return

    df = pd.DataFrame(models)

    show_kpis([

        (
            "Registered Agents",
            len(df),
            BLUE
        ),

        (
            "Distinct Models",
            df["model_name"].nunique(),
            BLUE
        ),

        (
            "Distinct Versions",
            df["model_version"].nunique(),
            GREEN
        )

    ])

    st.divider()

    tab1, tab2, tab3 = st.tabs([

        "Model Inventory",

        "Version Management",

        "Change History"

    ])

    # --------------------------------------
    # MODEL INVENTORY
    # --------------------------------------

    with tab1:

        st.subheader("Registered AI Models")

        display = df.drop(
            columns=["service_id"]
        ).rename(columns={

            "service_name": "AI Agent",

            "owner": "Service Owner",

            "model_name": "Model",

            "model_version": "Current Version",

            "input_rate_gbp": "Input £ / Million Tokens",

            "output_rate_gbp": "Output £ / Million Tokens"

        })

        st.dataframe(
            display,
            hide_index=True,
            width="stretch"
        )

        st.divider()

        for model in models:

            with st.container(border=True):

                st.subheader(
                    model["service_name"]
                )

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "Model",
                    model["model_name"]
                )

                col2.metric(
                    "Version",
                    model["model_version"]
                )

                col3.metric(
                    "Environment",
                    "Development"
                )

                st.caption(
                    f'Service owner: {model["owner"]}'
                )

        st.download_button(

            "Export Model Registry",

            display.to_csv(index=False),

            file_name="sentinel_model_registry.csv",

            mime="text/csv"

        )

    # --------------------------------------
    # VERSION MANAGEMENT
    # --------------------------------------

    with tab2:

        st.subheader("Update Model Configuration")

        st.info(
            "Version changes modify local model metadata only. "
            "No actual AI model is deployed."
        )

        model_map = {
            m["service_id"]: m
            for m in models
        }

        selected = st.selectbox(

            "Select AI Agent",

            list(model_map),

            format_func=lambda value:
                model_map[value]["service_name"]

        )

        model = model_map[selected]

        st.write(
            "Current model:",
            model["model_name"]
        )

        st.write(
            "Current version:",
            model["model_version"]
        )

        with st.form(
            f"model_update_{selected}"
        ):

            new_version = st.text_input(
                "New Model Version",
                placeholder="1.3.0"
            )

            actor = st.text_input(
                "Operator",
                value="Demo Operator"
            )

            note = st.text_area(
                "Change Justification",
                placeholder=(
                    "Describe the model update "
                    "and validation performed."
                )
            )

            confirmed = st.checkbox(
                "Confirm simulated configuration change."
            )

            submitted = st.form_submit_button(
                "Update Model Version",
                type="primary"
            )

        if submitted:

            if not confirmed:

                st.error(
                    "Confirm the change before continuing."
                )

            else:

                try:

                    update_model_version(
                        selected,
                        new_version,
                        actor,
                        note
                    )

                    save_message(
                        "Model version updated. Any existing "
                        "readiness acceptance requires reassessment."
                    )

                except Exception as error:

                    st.error(str(error))

        st.caption(
            "Historical Agent Health reports use current "
            "model metadata rather than historical versions."
        )

    # --------------------------------------
    # MODEL CHANGE HISTORY
    # --------------------------------------

    with tab3:

        st.subheader("Model Change History")

        events = [
            e for e in get_audit_events()
            if e["category"] == "Model"
        ]

        if events:

            st.dataframe(
                pd.DataFrame(events),
                hide_index=True,
                width="stretch"
            )

        else:

            st.info("No model changes recorded.")


# ==========================================
# PAGE 2 - OPERATIONAL READINESS
# ==========================================

def render_operational_readiness():

    st.title("Operational Readiness")

    st.caption(
        "Service onboarding, operational acceptance "
        "and readiness assessments."
    )

    show_message()

    services = get_readiness()

    if not services:

        st.info("No registered services.")

        return

    total = len(services)

    accepted = sum(
        s["status"] == "Accepted"
        for s in services
    )

    drafts = sum(
        s["status"] == "Draft"
        for s in services
    )

    not_assessed = total - accepted - drafts

    st.divider()

    show_kpis([

        ("Registered Services", total, BLUE),

        ("Accepted", accepted, GREEN),

        ("Draft Assessments", drafts, AMBER),

        ("Not Assessed", not_assessed, RED)

    ])

    st.divider()

    tab1, tab2 = st.tabs([

        "Readiness Overview",

        "Service Assessment"

    ])

    # --------------------------------------
    # READINESS OVERVIEW
    # --------------------------------------

    with tab1:

        st.subheader("Portfolio Readiness")

        st.progress(
            accepted / total,
            text=f"{accepted} of {total} services accepted"
        )

        for service in services:

            with st.container(border=True):

                col1, col2 = st.columns([3, 1])

                with col1:

                    st.markdown(
                        f'**{service["service_name"]}**'
                    )

                    st.caption(
                        f'Owner: {service["owner"]}'
                    )

                with col2:

                    status = service["status"]

                    if status == "Accepted":

                        st.success(status)

                    elif status == "Draft":

                        st.warning(status)

                    else:

                        st.info(status)

                completed = service["completed"]

                st.progress(

                    completed / len(CRITERIA),

                    text=(
                        f"{completed}/{len(CRITERIA)} "
                        "criteria recorded"
                    )

                )

                if service["updated_at"]:

                    st.caption(

                        f'Last assessment: '
                        f'{service["updated_at"]} UTC'

                    )

        st.divider()

        display = pd.DataFrame(services)[[

            "service_name",

            "owner",

            "status",

            "completed",

            "updated_by",

            "updated_at"

        ]].rename(columns={

            "service_name": "Service",

            "owner": "Owner",

            "status": "Readiness Status",

            "completed": "Completed Criteria",

            "updated_by": "Assessed By",

            "updated_at": "Updated (UTC)"

        })

        st.dataframe(
            display,
            hide_index=True,
            width="stretch"
        )

        st.download_button(

            "Export Readiness Register",

            display.to_csv(index=False),

            file_name="sentinel_readiness.csv",

            mime="text/csv"

        )

    # --------------------------------------
    # SERVICE ASSESSMENT
    # --------------------------------------

    with tab2:

        st.subheader("Service Readiness Assessment")

        service_map = {

            s["service_id"]: s

            for s in services

        }

        selected = st.selectbox(

            "Select Service",

            list(service_map),

            format_func=lambda value:
                service_map[value]["service_name"]

        )

        service = service_map[selected]

        st.write(
            "Current status:",
            service["status"]
        )

        st.caption(
            "Each criterion requires operator assessment. "
            "Checking a box records an attestation, "
            "not independently verified evidence."
        )

        with st.form(
            f"readiness_form_{selected}"
        ):

            checks = []

            for index, criterion in enumerate(CRITERIA):

                checked = st.checkbox(

                    criterion,

                    value=criterion in service["checks"],

                    key=f"readiness_{selected}_{index}"

                )

                if checked:

                    checks.append(criterion)

            evidence = st.text_area(

                "Assessment Evidence",

                value=service["evidence"] or "",

                placeholder=(
                    "Record supporting documentation, "
                    "validation results and operational notes."
                )

            )

            actor = st.text_input(

                "Assessed By",

                value=service["updated_by"]
                or "Demo Operator"

            )

            confirmed = st.checkbox(

                "I have reviewed the evidence and "
                "confirm simulated operational acceptance."

            )

            col1, col2 = st.columns(2)

            with col1:

                draft = st.form_submit_button(
                    "Save Draft"
                )

            with col2:

                accept = st.form_submit_button(

                    "Accept Service",

                    type="primary"

                )

        if draft or accept:

            if accept and not confirmed:

                st.error(
                    "Confirm operational acceptance first."
                )

            else:

                try:

                    save_readiness(

                        selected,

                        checks,

                        evidence,

                        actor,

                        accept=accept

                    )

                    save_message(

                        "Service readiness accepted."

                        if accept

                        else "Readiness draft saved."

                    )

                except Exception as error:

                    st.error(str(error))

        st.caption(

            "All six criteria and an evidence note "
            "are required for acceptance. "
            "Saving a draft withdraws previous acceptance. "
            "A model version change also requires reassessment."

        )


# ==========================================
# PAGE 3 - AUDIT & GOVERNANCE
# ==========================================

def render_audit_governance():

    st.title("Audit & Governance")

    st.caption(
        "Centralised operational audit history, "
        "governance indicators and risk monitoring."
    )

    st.button("Refresh Governance")

    summary = get_governance_summary()

    total = summary["services"]

    accepted = summary["accepted"]

    outstanding = total - accepted

    readiness_rate = (

        accepted / total * 100

        if total else 0

    )

    st.divider()

    show_kpis([

        (
            "Registered Services",
            total,
            BLUE
        ),

        (
            "Registered Agents",
            summary["models"],
            BLUE
        ),

        (
            "Operationally Accepted",
            accepted,
            GREEN
        ),

        (
            "Readiness Rate",
            f"{readiness_rate:.0f}%",
            GREEN if total and readiness_rate == 100
            else AMBER
        )

    ])

    show_kpis([

        (
            "Outstanding Assessments",
            outstanding,
            AMBER
        ),

        (
            "Expired Credentials",
            summary["expired"],
            RED
        ),

        (
            "Critical Active Incidents",
            summary["critical"],
            RED
        )

    ])

    st.divider()

    tab1, tab2, tab3 = st.tabs([

        "Governance Controls",

        "Audit History",

        "Audit Analytics"

    ])

    events = get_audit_events()

    # --------------------------------------
    # GOVERNANCE CONTROLS
    # --------------------------------------

    with tab1:

        st.subheader("Operational Governance Controls")

        controls = [

            {
                "Control": "Operational Readiness",
                "Outstanding": outstanding,
                "Status": (
                    "Review Required"
                    if outstanding
                    else "Clear"
                ),
                "Action": (
                    "Complete outstanding service assessments."
                )
            },

            {
                "Control": "Credential Expiry",
                "Outstanding": summary["expired"],
                "Status": (
                    "Review Required"
                    if summary["expired"]
                    else "Clear"
                ),
                "Action": (
                    "Investigate expired service credentials."
                )
            },

            {
                "Control": "Critical Incidents",
                "Outstanding": summary["critical"],
                "Status": (
                    "Review Required"
                    if summary["critical"]
                    else "Clear"
                ),
                "Action": (
                    "Investigate and resolve critical incidents."
                )
            }

        ]

        for control in controls:

            with st.container(border=True):

                col1, col2 = st.columns([3, 1])

                with col1:

                    st.markdown(
                        f'**{control["Control"]}**'
                    )

                    st.caption(
                        control["Action"]
                    )

                with col2:

                    if control["Outstanding"]:

                        st.warning(
                            f'{control["Outstanding"]} outstanding'
                        )

                    else:

                        st.success("Clear")

        st.dataframe(

            pd.DataFrame(controls),

            hide_index=True,

            width="stretch"

        )

        st.caption(

            "These indicators represent local demonstration "
            "controls, not formal compliance certification."

        )

    # --------------------------------------
    # CENTRALISED AUDIT HISTORY
    # --------------------------------------

    with tab2:

        st.subheader("Operational Audit History")

        if not events:

            st.info("No audit events available.")

        else:

            df = pd.DataFrame(events)

            col1, col2 = st.columns(2)

            with col1:

                category = st.selectbox(

                    "Audit Category",

                    ["All"] + sorted(
                        df["category"].unique().tolist()
                    )

                )

            with col2:

                service = st.selectbox(

                    "Service",

                    ["All"] + sorted(
                        df["service_name"].unique().tolist()
                    )

                )

            search = st.text_input(

                "Search Audit Events",

                placeholder=(
                    "Incident ID, operator, action or note..."
                )

            )

            filtered = df.copy()

            if category != "All":

                filtered = filtered[
                    filtered["category"] == category
                ]

            if service != "All":

                filtered = filtered[
                    filtered["service_name"] == service
                ]

            if search.strip():

                searchable = (

                    filtered.fillna("")
                    .astype(str)
                    .agg(" ".join, axis=1)

                )

                filtered = filtered[

                    searchable.str.contains(

                        search,

                        case=False,

                        regex=False,

                        na=False

                    )

                ]

            st.caption(
                f"{len(filtered)} matching audit events."
            )

            display = filtered.rename(columns={

                "timestamp": "Timestamp (UTC)",

                "category": "Category",

                "service_name": "Service",

                "action": "Action",

                "actor": "Operator",

                "message": "Details"

            })

            st.dataframe(

                display,

                hide_index=True,

                width="stretch",

                height=500

            )

            st.download_button(

                "Export Audit History",

                display.to_csv(index=False),

                file_name="sentinel_audit_history.csv",

                mime="text/csv"

            )

            st.caption(

                "The most recent 2,000 audit events are "
                "available. Account events without a stored "
                "actor are labelled Not recorded."

            )

    # --------------------------------------
    # AUDIT ANALYTICS
    # --------------------------------------

    with tab3:

        st.subheader("Audit Activity Analytics")

        if not events:

            st.info("No audit activity to analyse.")

        else:

            df = pd.DataFrame(events)

            st.caption(
                "Charts reflect the latest 2,000 audit events."
            )

            categories = (

                df.groupby("category")

                .size()

                .reset_index(name="Events")

            )

            fig = px.pie(

                categories,

                names="category",

                values="Events",

                hole=0.6

            )

            st.subheader("Audit Events by Category")

            show_chart(
                fig,
                "governance_categories"
            )

            df["date"] = pd.to_datetime(

                df["timestamp"],

                utc=True,

                errors="coerce"

            ).dt.floor("D")

            trend = (

                df.groupby(["date", "category"])

                .size()

                .reset_index(name="Events")

            )

            fig = px.bar(

                trend,

                x="date",

                y="Events",

                color="category",

                labels={

                    "date": "Date (UTC)",

                    "category": "Audit Category"

                }

            )

            st.subheader("Audit Activity Over Time")

            show_chart(
                fig,
                "governance_timeline"
            )

            actions = (

                df.groupby("action")

                .size()

                .reset_index(name="Events")

                .sort_values("Events")

            )

            fig = px.bar(

                actions,

                x="Events",

                y="action",

                orientation="h",

                color_discrete_sequence=[BLUE]

            )

            fig.update_yaxes(
                automargin=True
            )

            st.subheader("Operational Actions")

            show_chart(
                fig,
                "governance_actions"
            )

    st.divider()

    st.caption(

        "SENTINEL 2.0 | Synthetic Governance | "
        "Operator identities are not authenticated. "
        "Audit records are not tamper-proof."

    )
