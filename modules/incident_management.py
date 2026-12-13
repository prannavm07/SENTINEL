
import streamlit as st
import pandas as pd
import plotly.express as px

from components.ui import metric_card

from database.repository import get_services

from database.incident_queries import (
    get_incidents,
    get_incident_summary,
    get_incident_metrics,
    get_incident_events,
    get_incident_evidence,
    get_upstream_dependencies,
    update_incident,
    create_manual_incident
)


# ==========================================
# DESIGN CONSTANTS
# ==========================================

BLUE = "#38BDF8"
GREEN = "#4ADE80"
AMBER = "#FBBF24"
RED = "#F87171"
GREY = "#94A3B8"
PURPLE = "#A78BFA"

PRIORITY_COLORS = {
    "P1": RED,
    "P2": AMBER,
    "P3": BLUE,
    "P4": GREY
}

STATUS_COLORS = {
    "Open": RED,
    "Investigating": AMBER,
    "Resolved": GREEN
}


# ==========================================
# REUSABLE DISPLAY FUNCTIONS
# ==========================================

def show_kpis(items):

    columns = st.columns(len(items))

    for column, item in zip(columns, items):

        with column:
            metric_card(*item)


def format_duration(value, unit="min"):

    if pd.isna(value):
        return "N/A"

    return f"{value:,.1f} {unit}"


def show_chart(fig, key):

    fig.update_layout(

        template="plotly_dark",

        paper_bgcolor="#0B1120",

        plot_bgcolor="#151F30",

        font=dict(color="#CBD5E1"),

        margin=dict(l=20, r=20, t=40, b=50),

        height=360,

        legend=dict(orientation="h")

    )

    st.plotly_chart(
        fig,
        theme=None,
        width="stretch",
        key=key
    )


# ==========================================
# TAB 1 - INCIDENT QUEUE
# ==========================================

def render_queue(df):

    st.subheader("Operational Incident Queue")

    if df.empty:

        st.info("No incidents have been registered.")

        return

    col1, col2, col3 = st.columns(3)

    with col1:

        status = st.selectbox(

            "Incident Status",

            [
                "Active",
                "All",
                "Open",
                "Investigating",
                "Resolved"
            ]

        )

    with col2:

        priority = st.selectbox(

            "Priority",

            ["All", "P1", "P2", "P3", "P4"]

        )

    with col3:

        service = st.selectbox(

            "Affected Service",

            ["All"] + sorted(
                df["service_name"].unique().tolist()
            )

        )

    filtered = df.copy()

    if status == "Active":

        filtered = filtered[
            filtered["status"] != "Resolved"
        ]

    elif status != "All":

        filtered = filtered[
            filtered["status"] == status
        ]

    if priority != "All":

        filtered = filtered[
            filtered["priority"] == priority
        ]

    if service != "All":

        filtered = filtered[
            filtered["service_name"] == service
        ]

    search = st.text_input(

        "Search Incidents",

        placeholder="Incident ID, service or error message"

    )

    if search:

        text = (

            filtered["reference"].fillna("")

            + " "

            + filtered["service_name"].fillna("")

            + " "

            + filtered["description"].fillna("")

        )

        filtered = filtered[

            text.str.contains(
                search,
                case=False,
                regex=False,
                na=False
            )

        ]

    st.caption(
        f"Showing {len(filtered)} incident(s)"
    )

    if filtered.empty:

        st.info("No incidents match the filters.")

        return

    st.divider()

    # --------------------------------------
    # INCIDENT QUEUE CARDS
    # --------------------------------------

    for _, item in filtered.head(12).iterrows():

        with st.container(border=True):

            col1, col2 = st.columns([3, 1])

            with col1:

                st.markdown(
                    f'**{item["reference"]}**'
                    f' — {item["service_name"]}'
                )

                st.caption(item["description"])

            with col2:

                priority_color = PRIORITY_COLORS.get(
                    item["priority"], GREY
                )

                st.markdown(

                    f'<span style="color:{priority_color};'
                    f'font-weight:600">'
                    f'{item["priority"]} | '
                    f'{item["severity"]}</span>',

                    unsafe_allow_html=True

                )

                st.caption(item["status"])

            st.caption(

                f'Assigned: {item["assigned_to"]} | '

                f'Age: {item["age_minutes"]:,.1f} min | '

                f'Source: {item["source"]}'

            )

            if (
                item["status"] != "Resolved"
                and pd.notna(item["recovered_at"])
            ):

                st.success(
                    "Recovery detected. "
                    "Awaiting operator resolution."
                )

    if len(filtered) > 12:

        st.caption(
            "First 12 incidents shown as cards. "
            "Full results are available below."
        )

    st.divider()

    # --------------------------------------
    # INCIDENT REGISTER
    # --------------------------------------

    st.subheader("Incident Register")

    display = filtered[[

        "reference",
        "service_name",
        "priority",
        "severity",
        "status",
        "assigned_to",
        "source",
        "created_at",
        "recovered_at",
        "resolved_at",
        "age_minutes",
        "description"

    ]].rename(columns={

        "reference": "Incident ID",

        "service_name": "Service",

        "priority": "Priority",

        "severity": "Severity",

        "status": "Status",

        "assigned_to": "Assigned Team",

        "source": "Source",

        "created_at": "Created (UTC)",

        "recovered_at": "Recovery (UTC)",

        "resolved_at": "Resolved (UTC)",

        "age_minutes": "Age (min)",

        "description": "Description"

    })

    st.dataframe(
        display,
        hide_index=True,
        width="stretch"
    )

    st.download_button(

        "Export Filtered Incidents",

        display.to_csv(index=False),

        file_name="sentinel_incidents.csv",

        mime="text/csv"

    )


# ==========================================
# TAB 2 - INCIDENT INVESTIGATION
# ==========================================

def render_investigation(df):

    st.subheader("Incident Investigation Workspace")

    if df.empty:

        st.info("No incidents available.")

        return

    selected = st.selectbox(

        "Select Incident",

        df["incident_id"].tolist(),

        format_func=lambda incident_id: (

            df.loc[
                df["incident_id"] == incident_id,
                "reference"
            ].iloc[0]

            + " | "

            + df.loc[
                df["incident_id"] == incident_id,
                "service_name"
            ].iloc[0]

        )

    )

    item = df[
        df["incident_id"] == selected
    ].iloc[0]

    incident_id = int(item["incident_id"])

    st.divider()

    st.subheader(

        f'{item["reference"]} — '

        f'{item["service_name"]}'

    )

    st.caption(item["description"])

    show_kpis([

        (
            "Priority",
            item["priority"],
            PRIORITY_COLORS[item["priority"]]
        ),

        (
            "Incident Status",
            item["status"],
            STATUS_COLORS[item["status"]]
        ),

        (
            "Incident Age",
            format_duration(item["age_minutes"]),
            BLUE
        ),

        (
            "Latest Service Health",
            item["current_health"],
            GREEN if item["current_health"] == "Healthy"
            else RED if item["current_health"] == "Critical"
            else AMBER
        )

    ])

    st.write("Assigned team:", item["assigned_to"])

    st.write("Created:", item["created_at"], "UTC")

    st.write("Source:", item["source"])

    if pd.notna(item["last_checked_at"]):

        st.caption(
            f'Last incident health evaluation: '
            f'{item["last_checked_at"]} UTC'
        )

    recovered = pd.notna(item["recovered_at"])

    if item["status"] == "Resolved":

        st.success("Incident has been resolved.")

        st.write(
            "Resolution:",
            item["resolution_note"] or "Not recorded"
        )

    elif recovered:

        st.success(

            "Two consecutive healthy checks recorded. "
            "Review current telemetry before resolving."

        )

    elif item["source"] == "Automatic":

        st.warning(

            "Recovery not yet validated. "
            "Two consecutive healthy checks are required."

        )

    st.divider()

    # --------------------------------------
    # OPERATOR ACTIONS
    # --------------------------------------

    st.subheader("Incident Actions")

    if item["status"] != "Resolved":

        actions = ["Assign", "Add note"]

        if item["status"] == "Open":

            actions.insert(0, "Investigate")

        if item["status"] == "Investigating":

            if recovered or item["source"] == "Manual":

                actions.append("Resolve")

        action = st.selectbox(

            "Select Action",

            actions,

            key=f"incident_action_{incident_id}"

        )

        with st.form(
            key=f"incident_form_{incident_id}_{action}",
            clear_on_submit=True
        ):

            value = ""

            if action == "Assign":

                value = st.text_input(

                    "Assign to Team or Operator",

                    value=item["assigned_to"] or ""

                )

            note = st.text_area(

                "Investigation / Resolution Note",

                placeholder=(
                    "Record investigation findings, "
                    "corrective actions and evidence."
                )

            )

            if action == "Resolve":

                confirmed = st.checkbox(

                    "I have reviewed the incident "
                    "and confirmed resolution."

                )

            else:

                confirmed = True

            submitted = st.form_submit_button(

                "Execute Action",

                type="primary"

            )

        if submitted:

            if not confirmed:

                st.error(
                    "Confirm resolution before continuing."
                )

            else:

                try:

                    update_incident(

                        incident_id,

                        action,

                        value=value,

                        note=note

                    )

                    st.session_state[
                        "incident_message"
                    ] = (

                        f'{item["reference"]}: '
                        f'{action} completed.'

                    )

                    st.rerun()

                except Exception as error:

                    st.error(str(error))

    else:

        st.info(
            "Resolved incidents are read-only."
        )

    st.divider()

    # --------------------------------------
    # UPSTREAM DEPENDENCY EVIDENCE
    # --------------------------------------

    st.subheader("Upstream Dependency Health")

    dependencies = get_upstream_dependencies(

        int(item["service_id"])

    )

    st.caption(

        "Latest recorded dependency health. "
        "This is investigation context, "
        "not confirmed root-cause evidence."

    )

    if dependencies:

        for dependency in dependencies:

            with st.container(border=True):

                st.write(
                    dependency["service_name"]
                )

                status = dependency["health_status"]

                message = (
                    f'{status} | '
                    f'{dependency["latency_ms"]} ms'
                )

                if status == "Critical":

                    st.error(message)

                elif status == "Degraded":

                    st.warning(message)

                elif status == "Healthy":

                    st.success(message)

                else:

                    st.info(message)

                st.caption(

                    f'Last check: '
                    f'{dependency["recorded_at"]} UTC'

                )

    else:

        st.info(
            "No direct upstream dependencies registered."
        )

    st.divider()

    # --------------------------------------
    # EXECUTION EVIDENCE
    # --------------------------------------

    st.subheader("Execution Evidence")

    evidence = get_incident_evidence(incident_id)

    if evidence:

        evidence_df = pd.DataFrame(evidence)

        failures_only = st.checkbox(

            "Show unsuccessful executions only",

            value=True,

            key=f"incident_evidence_{incident_id}"

        )

        if failures_only:

            evidence_df = evidence_df[

                evidence_df["execution_status"].isin(
                    ["Failed", "Timeout"]
                )

            ]

        st.dataframe(

            evidence_df.rename(columns={

                "execution_id": "Execution ID",

                "executed_at": "Timestamp (UTC)",

                "execution_status": "Result",

                "duration_ms": "Duration (ms)",

                "error_message": "Error Evidence"

            }),

            hide_index=True,

            width="stretch"

        )

        st.caption(

            "Up to 100 recent executions within "
            "the incident evidence window."

        )

    else:

        st.info("No execution evidence available.")

    st.divider()

    # --------------------------------------
    # INCIDENT TIMELINE
    # --------------------------------------

    st.subheader("Incident Timeline & Audit History")

    events = get_incident_events(incident_id)

    if not events:

        st.info("No audit events available.")

        return

    for event in events:

        with st.container(border=True):

            st.caption(
                f'{event["event_at"]} UTC'
            )

            st.markdown(
                f'**{event["event_type"]}**'
            )

            st.caption(
                f'Actor: {event["actor"]}'
            )

            st.write(event["message"])

    audit = pd.DataFrame(events)

    st.download_button(

        "Export Incident Timeline",

        audit.to_csv(index=False),

        file_name=(
            f'{item["reference"]}_timeline.csv'
        ),

        mime="text/csv"

    )


# ==========================================
# TAB 3 - INCIDENT ANALYTICS
# ==========================================

def render_analytics(df, metrics):

    st.subheader("Incident Performance Analytics")

    show_kpis([

        (
            "MTTD",
            format_duration(
                metrics["mttd_seconds"],
                "sec"
            ),
            BLUE
        ),

        (
            "MTTR",
            format_duration(
                metrics["mttr_minutes"],
                "min"
            ),
            PURPLE
        ),

        (
            "Resolved Sample",
            metrics["resolved_sample_count"],
            GREEN
        )

    ])

    st.caption(

        "Lifetime metrics for automatic incidents. "
        "MTTD uses the first observed abnormal check, "
        "not the actual underlying failure onset."

    )

    if df.empty:

        st.info("No incident analytics available.")

        return

    st.divider()

    col1, col2 = st.columns(2)

    # --------------------------------------
    # PRIORITY DISTRIBUTION
    # --------------------------------------

    with col1:

        st.subheader("Incidents by Priority")

        priorities = (

            df["priority"]
            .value_counts()
            .rename_axis("Priority")
            .reset_index(name="Count")

        )

        fig = px.pie(

            priorities,

            names="Priority",

            values="Count",

            hole=0.6,

            color="Priority",

            color_discrete_map=PRIORITY_COLORS

        )

        show_chart(fig, "incident_priority_chart")

    # --------------------------------------
    # STATUS DISTRIBUTION
    # --------------------------------------

    with col2:

        st.subheader("Incident Status Distribution")

        statuses = (

            df["status"]
            .value_counts()
            .rename_axis("Status")
            .reset_index(name="Count")

        )

        fig = px.bar(

            statuses,

            x="Status",

            y="Count",

            color="Status",

            color_discrete_map=STATUS_COLORS,

            text_auto=True

        )

        show_chart(fig, "incident_status_chart")

    st.divider()

    # --------------------------------------
    # INCIDENT VOLUME OVER TIME
    # --------------------------------------

    st.subheader("Incident Volume Over Time")

    trend = df.copy()

    trend["date"] = pd.to_datetime(

        trend["created_at"],

        utc=True

    ).dt.floor("D")

    daily = (

        trend.groupby(["date", "priority"])

        .size()

        .reset_index(name="Incidents")

    )

    fig = px.bar(

        daily,

        x="date",

        y="Incidents",

        color="priority",

        color_discrete_map=PRIORITY_COLORS,

        labels={

            "date": "Date (UTC)",

            "priority": "Priority"

        }

    )

    show_chart(fig, "incident_volume_chart")

    st.divider()

    # --------------------------------------
    # MOST AFFECTED SERVICES
    # --------------------------------------

    st.subheader("Incidents by Affected Service")

    service_counts = (

        df.groupby("service_name")

        .size()

        .reset_index(name="Incidents")

        .sort_values("Incidents")

    )

    fig = px.bar(

        service_counts,

        x="Incidents",

        y="service_name",

        orientation="h",

        color_discrete_sequence=[BLUE],

        text_auto=True

    )

    fig.update_yaxes(automargin=True)

    show_chart(fig, "incidents_by_service")

    st.divider()

    # --------------------------------------
    # ACTIVE INCIDENT AGEING
    # --------------------------------------

    st.subheader("Active Incident Ageing")

    active = df[

        df["status"] != "Resolved"

    ].copy()

    if active.empty:

        st.success("No active incidents.")

    else:

        active = active.sort_values(
            "age_minutes"
        )

        fig = px.bar(

            active,

            x="age_minutes",

            y="reference",

            color="priority",

            orientation="h",

            color_discrete_map=PRIORITY_COLORS,

            hover_data=["service_name"],

            labels={

                "age_minutes": "Incident Age (Minutes)",

                "reference": "Incident",

                "priority": "Priority"

            }

        )

        show_chart(fig, "incident_ageing")

        st.dataframe(

            active[[

                "reference",

                "service_name",

                "priority",

                "assigned_to",

                "status",

                "age_minutes"

            ]].sort_values(
                "age_minutes",
                ascending=False
            ),

            hide_index=True,

            width="stretch"

        )


# ==========================================
# TAB 4 - MANUAL INCIDENT REGISTRATION
# ==========================================

def render_registration():

    st.subheader("Register Manual Incident")

    st.caption(

        "Register a P4 advisory incident requiring "
        "operational investigation."

    )

    services = get_services()

    if not services:

        st.info("No registered services.")

        return

    names = {

        service["service_id"]:
            service["service_name"]

        for service in services

    }

    with st.form(
        "manual_incident_form",
        clear_on_submit=True
    ):

        selected = st.selectbox(

            "Affected Service",

            list(names),

            format_func=lambda value: names[value]

        )

        description = st.text_area(

            "Incident Description",

            placeholder=(
                "Describe the operational issue "
                "or investigation requirement."
            )

        )

        st.caption("Initial priority: P4 — Low")

        submitted = st.form_submit_button(

            "Create Incident",

            type="primary"

        )

    if submitted:

        try:

            incident_id = create_manual_incident(

                int(selected),

                description

            )

            st.session_state[
                "incident_message"
            ] = (

                f"INC-{incident_id:04d} "
                "created successfully."

            )

            st.rerun()

        except Exception as error:

            st.error(str(error))


# ==========================================
# MAIN INCIDENT MANAGEMENT PAGE
# ==========================================

def render():

    st.title("Incident Management")

    st.caption(

        "Incident detection, investigation, "
        "operational response and recovery."

    )

    st.caption(

        "Development Environment | Synthetic Incidents"

    )

    message = st.session_state.pop(

        "incident_message",

        None

    )

    if message:

        st.success(message)

    st.button("Refresh Incidents")

    incidents = get_incidents()

    summary = get_incident_summary(incidents)

    metrics = get_incident_metrics()

    df = pd.DataFrame(incidents)

    st.divider()

    # --------------------------------------
    # INCIDENT KPI CARDS
    # --------------------------------------

    show_kpis([

        (
            "Active Incidents",
            summary["active"],
            BLUE
        ),

        (
            "P1 Critical",
            summary["critical"],
            RED
        ),

        (
            "Investigating",
            summary["investigating"],
            AMBER
        ),

        (
            "Resolved",
            summary["resolved"],
            GREEN
        )

    ])

    show_kpis([

        (
            "Open Incidents",
            summary["open"],
            RED
        ),

        (
            "Recovery Ready",
            summary["recovery_ready"],
            GREEN
        ),

        (
            "Total Incidents",
            summary["total"],
            BLUE
        )

    ])

    st.divider()

    # --------------------------------------
    # INVESTIGATION WORKSPACE
    # --------------------------------------

    tab1, tab2, tab3, tab4 = st.tabs([

        "Incident Queue",

        "Investigation",

        "Incident Analytics",

        "Register Incident"

    ])

    with tab1:

        render_queue(df)

    with tab2:

        render_investigation(df)

    with tab3:

        render_analytics(df, metrics)

    with tab4:

        render_registration()

    st.divider()

    st.caption(

        "SENTINEL 2.0 | Incident Management | "

        "All incidents and operator actions "
        "are local simulations."

    )
