
import streamlit as st
import pandas as pd

from contextlib import closing

from components.ui import metric_card
from database.connection import get_connection
from database.queries import get_latest_service_health
from database.live_queries import (
    get_worker_heartbeat,
    get_execution_summary
)
from database.incident_queries import get_incidents


# ==========================================
# DESIGN CONSTANTS
# ==========================================

BLUE = "#38BDF8"
GREEN = "#4ADE80"
AMBER = "#FBBF24"
RED = "#F87171"
GREY = "#94A3B8"


# ==========================================
# DISPLAY UTILITIES
# ==========================================

def show_kpis(items):
    columns = st.columns(len(items))

    for column, item in zip(columns, items):
        with column:
            metric_card(*item)


def seconds_since(timestamp):
    if not timestamp:
        return None

    timestamp = pd.to_datetime(
        timestamp,
        utc=True,
        errors="coerce"
    )

    if pd.isna(timestamp):
        return None

    return max(
        0,
        (pd.Timestamp.now(tz="UTC") - timestamp)
        .total_seconds()
    )


def format_age(seconds):
    if seconds is None:
        return "Unknown"

    if seconds < 60:
        return f"{seconds:.0f} sec ago"

    if seconds < 3600:
        return f"{seconds / 60:.0f} min ago"

    if seconds < 86400:
        return f"{seconds / 3600:.1f} hours ago"

    return f"{seconds / 86400:.1f} days ago"


# ==========================================
# RECENT EXECUTION FAILURES
# ==========================================

def get_recent_failures():

    with closing(get_connection()) as c:

        return pd.read_sql_query("""
            SELECT
                e.execution_id AS "Execution ID",
                s.service_name AS "Service",
                e.execution_status AS "Result",
                e.duration_ms AS "Duration (ms)",
                e.error_message AS "Error",
                e.executed_at AS "Timestamp (UTC)"

            FROM execution_logs e

            JOIN services s
                ON e.service_id = s.service_id

            WHERE e.execution_status IN (
                'Failed', 'Timeout'
            )

            AND e.executed_at >= datetime(
                'now', '-24 hours'
            )

            AND e.executed_at <= CURRENT_TIMESTAMP

            ORDER BY
                e.executed_at DESC,
                e.execution_id DESC

            LIMIT 15
        """, c)


# ==========================================
# MONITORING WORKER STATUS
# ==========================================

def render_worker(heartbeat):

    if not heartbeat:
        st.warning(
            "Monitoring worker heartbeat unavailable."
        )
        return

    interval = heartbeat["interval_seconds"]

    age = seconds_since(
        heartbeat["updated_at"]
    )

    threshold = max(
        interval * 2 + 10,
        30
    )

    status = heartbeat["status"]

    if status == "Stopped":

        st.warning(
            "Monitoring worker stopped."
        )

    elif age is None or age > threshold:

        st.error(
            "Monitoring worker heartbeat is stale."
        )

    elif status == "Running":

        st.success(
            "Monitoring worker running | "
            f"Heartbeat {format_age(age)}"
        )

    elif status == "Error":

        st.error(
            "Monitoring worker reported an error."
        )

    else:

        st.info(
            f"Monitoring worker: {status}"
        )

    st.caption(
        f"Configured interval: {interval} seconds | "
        f"Last heartbeat: {heartbeat['updated_at']} UTC"
    )


# ==========================================
# PORTFOLIO HEALTH DISTRIBUTION
# ==========================================

def render_health_distribution(services):

    counts = {
        "Healthy": 0,
        "Degraded": 0,
        "Critical": 0,
        "Unknown": 0
    }

    colors = {
        "Healthy": GREEN,
        "Degraded": AMBER,
        "Critical": RED,
        "Unknown": GREY
    }

    for service in services:

        status = service["health_status"]

        if status not in counts:
            status = "Unknown"

        counts[status] += 1

    total = len(services)

    if not total:
        st.info("No registered services.")
        return

    segments = ""

    for status, count in counts.items():

        if count:

            percentage = count / total * 100

            segments += (
                f'<div style="width:{percentage}%;'
                f'background:{colors[status]};'
                'height:12px;"></div>'
            )

    st.markdown(
        '<div style="display:flex;'
        'border-radius:8px;overflow:hidden;">'
        + segments +
        '</div>',
        unsafe_allow_html=True
    )

    columns = st.columns(4)

    for column, (status, count) in zip(
        columns,
        counts.items()
    ):

        with column:
            st.metric(status, count)


# ==========================================
# SERVICE HEALTH REGISTER
# ==========================================

def render_service_register(
    services,
    heartbeat
):

    st.subheader("Service Health Register")

    if not services:
        st.info("No registered services.")
        return

    interval = (
        heartbeat["interval_seconds"]
        if heartbeat
        else 30
    )

    threshold = max(
        interval * 2 + 10,
        30
    )

    rows = []

    for service in services:

        age = seconds_since(
            service["recorded_at"]
        )

        freshness = (
            "Unknown" if age is None
            else "Stale" if age > threshold
            else "Recent"
        )

        rows.append({

            "Service": service["service_name"],

            "Type": service["service_type"],

            "Latest Health": service["health_status"],

            "Latency (ms)": service["latency_ms"],

            "Owner": service["owner"],

            "Last Check": format_age(age),

            "Telemetry": freshness

        })

    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        width="stretch"
    )

    st.caption(
        "Health reflects the latest recorded check. "
        "Stale telemetry should not be interpreted "
        "as confirmation of current availability."
    )


# ==========================================
# PRIORITY INCIDENT QUEUE
# ==========================================

def render_incident_queue(incidents):

    st.subheader("Priority Incident Queue")

    active = [
        incident for incident in incidents
        if incident["status"] != "Resolved"
    ]

    if not active:

        st.success("No active incidents.")

        return

    for incident in active[:5]:

        with st.container(border=True):

            col1, col2 = st.columns([3, 1])

            with col1:

                st.markdown(
                    f'**{incident["reference"]} — '
                    f'{incident["service_name"]}**'
                )

                st.caption(
                    incident["description"]
                )

            with col2:

                priority = incident["priority"]

                if priority == "P1":
                    st.error("P1 Critical")

                elif priority == "P2":
                    st.warning("P2 High")

                else:
                    st.info(
                        f'{priority} | '
                        f'{incident["severity"]}'
                    )

            st.caption(

                f'Assigned: {incident["assigned_to"]} | '

                f'Status: {incident["status"]} | '

                f'Age: {incident["age_minutes"]:.1f} min'

            )

            if incident["recovered_at"]:

                st.caption(
                    "Recovery evidence recorded. "
                    "Operator validation required."
                )

    st.caption(
        "Showing up to five active incidents. "
        "Open Incident Management for investigation."
    )


# ==========================================
# MAIN OVERVIEW
# ==========================================

@st.fragment(run_every="5s")
def render():

    st.title("Operational Command Centre")

    st.caption(
        "Portfolio-wide service monitoring, "
        "execution intelligence and incident response."
    )

    services = get_latest_service_health()

    heartbeat = get_worker_heartbeat()

    executions = get_execution_summary()

    incidents = get_incidents()

    total = len(services)

    healthy = sum(
        s["health_status"] == "Healthy"
        for s in services
    )

    degraded = sum(
        s["health_status"] == "Degraded"
        for s in services
    )

    critical = sum(
        s["health_status"] == "Critical"
        for s in services
    )

    active = [
        i for i in incidents
        if i["status"] != "Resolved"
    ]

    p1 = sum(
        i["severity"] == "Critical"
        for i in active
    )

    total_executions = executions[
        "total_executions"
    ]

    successful = executions[
        "successful_executions"
    ]

    unsuccessful = (
        total_executions - successful
    )

    rate = (
        successful / total_executions * 100
        if total_executions
        else None
    )

    average = executions[
        "average_duration_ms"
    ]

    # --------------------------------------
    # WORKER HEALTH
    # --------------------------------------

    render_worker(heartbeat)

    st.divider()

    # --------------------------------------
    # PRIMARY KPIS
    # --------------------------------------

    show_kpis([

        (
            "Monitored Services",
            total,
            BLUE
        ),

        (
            "Healthy Services",
            f"{healthy} / {total}",
            GREEN
        ),

        (
            "Active Incidents",
            len(active),
            RED if active else GREEN
        ),

        (
            "24H Success Rate",

            f"{rate:.2f}%"
            if rate is not None
            else "N/A",

            GREEN
            if rate is not None and rate >= 95
            else AMBER
        )

    ])

    show_kpis([

        (
            "Degraded Services",
            degraded,
            AMBER
        ),

        (
            "Critical Services",
            critical,
            RED
        ),

        (
            "P1 Incidents",
            p1,
            RED
        ),

        (
            "24H Executions",
            f"{total_executions:,}",
            BLUE
        )

    ])

    st.divider()

    # --------------------------------------
    # HEALTH DISTRIBUTION
    # --------------------------------------

    st.subheader("Portfolio Health")

    render_health_distribution(services)

    st.divider()

    render_service_register(
        services,
        heartbeat
    )

    st.divider()

    # --------------------------------------
    # PRIORITY INCIDENTS
    # --------------------------------------

    render_incident_queue(incidents)

    st.divider()

    # --------------------------------------
    # EXECUTION RELIABILITY
    # --------------------------------------

    st.subheader("Execution Reliability — Last 24 Hours")

    show_kpis([

        (
            "Successful",
            f"{successful:,}",
            GREEN
        ),

        (
            "Unsuccessful",
            f"{unsuccessful:,}",
            RED
        ),

        (
            "Average Duration",

            f"{average:,.0f} ms"
            if pd.notna(average)
            else "N/A",

            BLUE
        )

    ])

    st.caption(
        "95% is an illustrative success-rate "
        "colour threshold, not a portfolio-wide SLO."
    )

    st.divider()

    # --------------------------------------
    # RECENT FAILURES
    # --------------------------------------

    st.subheader("Recent Execution Failures")

    failures = get_recent_failures()

    if failures.empty:

        st.success(
            "No failed or timed-out executions "
            "recorded during the last 24 hours."
        )

    else:

        st.dataframe(

            failures,

            hide_index=True,

            width="stretch"

        )

    st.divider()

    # --------------------------------------
    # APPLICATION FOOTER
    # --------------------------------------

    refreshed = pd.Timestamp.now(
        tz="UTC"
    ).strftime("%d %b %Y, %H:%M:%S")

    st.caption(
        f"Last dashboard refresh: {refreshed} UTC | "
        "Automatic refresh every 5 seconds"
    )

    st.caption(
        "SENTINEL 2.0 | Development Environment | "
        "All operational data is synthetic."
    )
