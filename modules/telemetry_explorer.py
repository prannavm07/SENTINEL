
import streamlit as st
import pandas as pd
import plotly.express as px

from pathlib import Path
from contextlib import closing

from components.ui import metric_card
from database.connection import get_connection
from database.repository import get_services
from database.live_queries import get_worker_heartbeat


# ==========================================
# DESIGN CONSTANTS
# ==========================================

BLUE = "#38BDF8"
GREEN = "#4ADE80"
AMBER = "#FBBF24"
RED = "#F87171"

OUTCOME_COLORS = {
    "Success": GREEN,
    "Failed": RED,
    "Timeout": AMBER
}


# ==========================================
# DATABASE QUERIES
# ==========================================

def get_telemetry(
    hours,
    service_id=None,
    outcome="All",
    search=""
):

    filters = [
        "e.executed_at >= datetime('now', ?)",
        "e.executed_at <= datetime('now')"
    ]

    params = [f"-{hours} hours"]

    if service_id is not None:

        filters.append("e.service_id = ?")
        params.append(service_id)

    if outcome != "All":

        filters.append("e.execution_status = ?")
        params.append(outcome)

    if search.strip():

        filters.append("""
            instr(
                lower(
                    s.service_name || ' ' ||
                    CAST(e.execution_id AS TEXT) || ' ' ||
                    COALESCE(e.error_message, '')
                ),
                lower(?)
            ) > 0
        """)

        params.append(search.strip())

    base = """
        FROM execution_logs e

        JOIN services s
            ON e.service_id = s.service_id

        WHERE
    """ + " AND ".join(filters)

    frequency = (
        "%Y-%m-%d %H:00:00"
        if hours == 24
        else "%Y-%m-%d"
    )

    with closing(get_connection()) as c:

        c.execute("BEGIN")

        # Summary across the full filtered period

        summary = dict(c.execute("""

            SELECT

                COUNT(*) AS total,

                COUNT(
                    CASE WHEN e.execution_status = 'Success'
                    THEN 1 END
                ) AS successful,

                COUNT(
                    CASE WHEN e.execution_status = 'Failed'
                    THEN 1 END
                ) AS failed,

                COUNT(
                    CASE WHEN e.execution_status = 'Timeout'
                    THEN 1 END
                ) AS timeouts,

                AVG(e.duration_ms) AS average_duration,

                MAX(e.duration_ms) AS maximum_duration

        """ + base, params).fetchone())

        # Recent execution records

        logs = pd.read_sql_query("""

            SELECT

                e.execution_id,

                e.service_id,

                e.executed_at,

                s.service_name,

                s.service_type,

                e.execution_status,

                e.duration_ms,

                e.error_message

        """ + base + """

            ORDER BY
                e.executed_at DESC,
                e.execution_id DESC

            LIMIT 1000

        """, c, params=params)

        # Historical performance trends

        trend = pd.read_sql_query(f"""

            SELECT

                strftime(
                    '{frequency}',
                    e.executed_at
                ) AS period,

                COUNT(*) AS executions,

                COUNT(
                    CASE WHEN e.execution_status = 'Success'
                    THEN 1 END
                ) AS successful,

                COUNT(
                    CASE WHEN e.execution_status != 'Success'
                    THEN 1 END
                ) AS unsuccessful,

                AVG(e.duration_ms) AS average_duration

        """ + base + """

            GROUP BY 1

            ORDER BY 1

        """, c, params=params)

        # Error categories

        errors = pd.read_sql_query("""

            SELECT

                COALESCE(
                    NULLIF(e.error_message, ''),
                    'Unspecified error'
                ) AS error,

                COUNT(*) AS occurrences

        """ + base + """

            AND e.execution_status IN (
                'Failed', 'Timeout'
            )

            GROUP BY 1

            ORDER BY occurrences DESC

        """, c, params=params)

        # Performance by service

        performance = pd.read_sql_query("""

            SELECT

                s.service_name,

                COUNT(*) AS executions,

                COUNT(
                    CASE WHEN e.execution_status = 'Success'
                    THEN 1 END
                ) AS successful,

                COUNT(
                    CASE WHEN e.execution_status != 'Success'
                    THEN 1 END
                ) AS unsuccessful,

                ROUND(
                    AVG(e.duration_ms),
                    2
                ) AS average_duration,

                MAX(e.duration_ms) AS maximum_duration

        """ + base + """

            GROUP BY s.service_id, s.service_name

            ORDER BY unsuccessful DESC

        """, c, params=params)

    return {
        "summary": summary,
        "logs": logs,
        "trend": trend,
        "errors": errors,
        "performance": performance
    }


# ==========================================
# RELATED SERVICE INCIDENTS
# ==========================================

def get_service_incidents(service_id):

    with closing(get_connection()) as c:

        return pd.read_sql_query("""

            SELECT

                incident_id,

                severity,

                status,

                description,

                created_at,

                resolved_at

            FROM incidents

            WHERE service_id = ?

            ORDER BY created_at DESC, incident_id DESC

            LIMIT 20

        """, c, params=[service_id])


# ==========================================
# REUSABLE DISPLAY FUNCTIONS
# ==========================================

def show_kpis(items):

    columns = st.columns(len(items))

    for column, item in zip(columns, items):

        with column:
            metric_card(*item)


def format_ms(value):

    if pd.isna(value):
        return "N/A"

    return f"{value:,.0f} ms"


def show_chart(fig, key):

    fig.update_layout(

        template="plotly_dark",

        paper_bgcolor="#0B1120",

        plot_bgcolor="#151F30",

        font=dict(
            color="#CBD5E1",
            size=12
        ),

        margin=dict(
            l=20,
            r=20,
            t=30,
            b=50
        ),

        height=360,

        legend=dict(
            orientation="h",
            y=-0.2
        )

    )

    fig.update_xaxes(gridcolor="#263244")
    fig.update_yaxes(gridcolor="#263244")

    st.plotly_chart(
        fig,
        theme=None,
        width="stretch",
        key=key
    )


# ==========================================
# TAB 1 - EXECUTION LOGS
# ==========================================

def render_logs(logs, total):

    st.subheader("Execution Logs")

    st.caption(
        f"Displaying {len(logs):,} of "
        f"{total:,} matching execution records. "
        "The latest 1,000 records are displayed."
    )

    if logs.empty:

        st.info(
            "No execution records match the selected filters."
        )

        return

    display = logs.drop(
        columns=["service_id"]
    ).rename(columns={

        "execution_id": "Execution ID",

        "executed_at": "Timestamp (UTC)",

        "service_name": "Service",

        "service_type": "Service Type",

        "execution_status": "Result",

        "duration_ms": "Duration (ms)",

        "error_message": "Error Message"

    })

    st.dataframe(

        display,

        hide_index=True,

        width="stretch",

        height=500

    )

    st.download_button(

        "Export Displayed Execution Logs",

        display.to_csv(index=False),

        file_name="sentinel_execution_logs.csv",

        mime="text/csv"

    )


# ==========================================
# TAB 2 - OPERATIONAL DIAGNOSTICS
# ==========================================

def render_diagnostics(data, hours):

    trend = data["trend"].copy()
    errors = data["errors"].copy()
    performance = data["performance"].copy()

    if trend.empty:

        st.info(
            "No telemetry available for analysis."
        )

        return

    trend["period"] = pd.to_datetime(
        trend["period"],
        utc=True
    )

    trend["success_rate"] = (

        trend["successful"]
        / trend["executions"] * 100

    )

    # Preserve gaps where no telemetry exists

    frequency = "h" if hours == 24 else "D"

    end = pd.Timestamp.now(tz="UTC")
    start = end - pd.Timedelta(hours=hours)

    timeline = pd.date_range(

        start=start.floor(frequency),

        end=end.floor(frequency),

        freq=frequency

    )

    trend = (

        trend.set_index("period")

        .reindex(timeline)

        .rename_axis("period")

        .reset_index()

    )

    # Execution volume

    st.subheader("Execution Volume Trend")

    fig = px.bar(

        trend,

        x="period",

        y=["successful", "unsuccessful"],

        color_discrete_map={

            "successful": GREEN,

            "unsuccessful": RED

        },

        labels={

            "period": "Time (UTC)",

            "value": "Executions",

            "variable": "Result"

        }

    )

    fig.update_layout(barmode="stack")

    show_chart(fig, "telemetry_volume")

    st.divider()

    col1, col2 = st.columns(2)

    with col1:

        st.subheader("Success Rate Trend")

        fig = px.line(

            trend,

            x="period",

            y="success_rate",

            markers=True,

            color_discrete_sequence=[GREEN],

            labels={

                "period": "Time (UTC)",

                "success_rate": "Success Rate (%)"

            }

        )

        fig.update_traces(connectgaps=False)

        fig.update_yaxes(
            range=[0, 105],
            ticksuffix="%"
        )

        show_chart(fig, "telemetry_success")

    with col2:

        st.subheader("Average Duration Trend")

        fig = px.line(

            trend,

            x="period",

            y="average_duration",

            markers=True,

            color_discrete_sequence=[BLUE],

            labels={

                "period": "Time (UTC)",

                "average_duration": "Duration (ms)"

            }

        )

        fig.update_traces(connectgaps=False)

        show_chart(fig, "telemetry_duration")

    st.divider()

    # Error investigation

    st.subheader("Most Frequent Errors")

    if errors.empty:

        st.success(
            "No unsuccessful executions "
            "match the current filters."
        )

    else:

        fig = px.bar(

            errors.head(15).sort_values(
                "occurrences"
            ),

            x="occurrences",

            y="error",

            orientation="h",

            color_discrete_sequence=[RED],

            text_auto=True,

            labels={

                "error": "Error Category",

                "occurrences": "Occurrences"

            }

        )

        fig.update_yaxes(automargin=True)

        show_chart(fig, "telemetry_errors")

    st.divider()

    # Service performance comparison

    st.subheader("Service Performance Comparison")

    performance["success_rate"] = (

        performance["successful"]
        / performance["executions"] * 100

    ).round(2)

    fig = px.bar(

        performance,

        x="unsuccessful",

        y="service_name",

        orientation="h",

        color_discrete_sequence=[RED],

        text_auto=True,

        labels={

            "service_name": "Service",

            "unsuccessful": "Unsuccessful Executions"

        }

    )

    fig.update_yaxes(automargin=True)

    show_chart(fig, "telemetry_service_errors")

    st.dataframe(

        performance.rename(columns={

            "service_name": "Service",

            "executions": "Executions",

            "successful": "Successful",

            "unsuccessful": "Unsuccessful",

            "average_duration": "Average (ms)",

            "maximum_duration": "Maximum (ms)",

            "success_rate": "Success Rate (%)"

        }),

        hide_index=True,

        width="stretch"

    )


# ==========================================
# TAB 3 - EXECUTION INVESTIGATION
# ==========================================

def render_investigation(logs):

    st.subheader("Execution Investigation")

    if logs.empty:

        st.info("No executions available.")

        return

    selected = st.selectbox(

        "Select Execution",

        logs["execution_id"].tolist(),

        format_func=lambda execution_id: (

            f'EXEC-{execution_id:06d} | '

            + logs.loc[
                logs["execution_id"] == execution_id,
                "service_name"
            ].iloc[0]

            + " | "

            + logs.loc[
                logs["execution_id"] == execution_id,
                "execution_status"
            ].iloc[0]

        )

    )

    record = logs[

        logs["execution_id"] == selected

    ].iloc[0]

    st.divider()

    st.subheader(
        f'EXEC-{int(selected):06d}'
    )

    result = record["execution_status"]

    show_kpis([

        (
            "Execution Result",
            result,
            OUTCOME_COLORS.get(result, BLUE)
        ),

        (
            "Duration",
            format_ms(record["duration_ms"]),
            BLUE
        ),

        (
            "Service Type",
            record["service_type"],
            BLUE
        )

    ])

    st.write(
        "Service:",
        record["service_name"]
    )

    st.write(
        "Timestamp:",
        record["executed_at"],
        "UTC"
    )

    if result == "Success":

        st.success(
            "Execution completed successfully."
        )

    else:

        message = record["error_message"]

        if pd.isna(message) or not message:

            message = "No error message recorded."

        st.error(str(message))

    st.divider()

    # Structured execution evidence

    st.subheader("Structured Execution Record")

    st.json({

        "execution_id": int(
            record["execution_id"]
        ),

        "service": record["service_name"],

        "service_type": record["service_type"],

        "timestamp_utc": record["executed_at"],

        "result": result,

        "duration_ms": (
            float(record["duration_ms"])
            if pd.notna(record["duration_ms"])
            else None
        ),

        "error": (
            record["error_message"]
            if pd.notna(record["error_message"])
            else None
        ),

        "environment": "Synthetic Development"

    })

    st.divider()

    # Service incident context

    st.subheader("Related Service Incidents")

    st.caption(

        "Recent incidents associated with this service. "
        "These records provide investigation context; "
        "they are not exact execution-to-incident links."

    )

    incidents = get_service_incidents(

        int(record["service_id"])

    )

    if incidents.empty:

        st.info(
            "No incidents recorded for this service."
        )

    else:

        incidents["incident_id"] = incidents[
            "incident_id"
        ].apply(
            lambda value: f"INC-{value:04d}"
        )

        st.dataframe(

            incidents.rename(columns={

                "incident_id": "Incident",

                "severity": "Severity",

                "status": "Status",

                "description": "Description",

                "created_at": "Created (UTC)",

                "resolved_at": "Resolved (UTC)"

            }),

            hide_index=True,

            width="stretch"

        )


# ==========================================
# TAB 4 - MONITORING WORKER LOGS
# ==========================================

def render_worker_logs():

    st.subheader("Monitoring Worker")

    heartbeat = get_worker_heartbeat()

    if heartbeat:

        col1, col2, col3 = st.columns(3)

        col1.metric(

            "Last Reported Status",

            heartbeat["status"]

        )

        col2.metric(

            "Monitoring Interval",

            f'{heartbeat["interval_seconds"]} sec'

        )

        updated = pd.to_datetime(

            heartbeat["updated_at"],

            utc=True

        )

        age = max(

            0,

            (
                pd.Timestamp.now(tz="UTC")
                - updated
            ).total_seconds()

        )

        col3.metric(

            "Heartbeat Age",

            f"{age:,.0f} sec"

        )

        stale_threshold = max(

            heartbeat["interval_seconds"] * 2 + 10,

            30

        )

        if age > stale_threshold:

            st.warning(

                "The last worker heartbeat is stale. "
                "Check whether the scheduler is running."

            )

        elif heartbeat["status"] == "Running":

            st.success(
                "Monitoring worker heartbeat is recent."
            )

        else:

            st.info(

                f'Worker last reported: '
                f'{heartbeat["status"]}'

            )

        st.caption(

            f'Last heartbeat: '
            f'{heartbeat["updated_at"]} UTC'

        )

    else:

        st.info(
            "No monitoring worker heartbeat available."
        )

    st.divider()

    st.subheader("Scheduler Log Viewer")

    path = (

        Path(__file__).resolve().parent.parent

        / "logs"

        / "monitor.log"

    )

    if not path.exists():

        st.info(

            "No scheduler log file found. "
            "Start the monitoring worker to generate logs."

        )

        return

    col1, col2 = st.columns(2)

    with col1:

        line_count = st.selectbox(

            "Recent Log Lines",

            [50, 100, 200, 500],

            index=2

        )

    with col2:

        search = st.text_input(

            "Search Worker Logs",

            placeholder="ERROR, WARNING, Billing..."

        )

    try:

        # Read at most the final 256 KB

        with path.open("rb") as log_file:

            log_file.seek(0, 2)

            size = log_file.tell()

            offset = max(0, size - 262144)

            log_file.seek(offset)

            lines = log_file.read().decode(

                "utf-8",

                errors="replace"

            ).splitlines()

        if offset > 0 and lines:

            lines = lines[1:]

    except OSError as error:

        st.error(f"Unable to read log: {error}")

        return

    lines = lines[-line_count:]

    if search.strip():

        lines = [

            line for line in lines

            if search.lower() in line.lower()

        ]

    content = "\n".join(lines)

    if not content:

        st.info("No matching log entries.")

        return

    st.code(

        content,

        language="text"

    )

    st.caption(

        f"{len(lines):,} log lines displayed."

    )

    st.download_button(

        "Export Displayed Worker Logs",

        content,

        file_name="sentinel_worker_logs.txt",

        mime="text/plain"

    )


# ==========================================
# MAIN TELEMETRY EXPLORER PAGE
# ==========================================

def render():

    st.title("Telemetry Explorer")

    st.caption(

        "Centralised execution monitoring, "
        "error investigation and operational diagnostics."

    )

    st.caption(
        "Development Environment | Synthetic Data"
    )

    st.button("Refresh Telemetry")

    st.divider()

    periods = {

        "Last 24 Hours": 24,

        "Last 7 Days": 168,

        "Last 30 Days": 720

    }

    services = get_services()

    service_names = {

        service["service_id"]:
            service["service_name"]

        for service in services

    }

    col1, col2, col3 = st.columns(3)

    with col1:

        period = st.selectbox(

            "Reporting Period",

            list(periods),

            index=1

        )

    with col2:

        service_id = st.selectbox(

            "Service",

            [None] + list(service_names),

            format_func=lambda value: (

                "All Services"

                if value is None

                else service_names[value]

            )

        )

    with col3:

        outcome = st.selectbox(

            "Execution Result",

            ["All", "Success", "Failed", "Timeout"]

        )

    search = st.text_input(

        "Search Telemetry",

        placeholder=(
            "Execution ID, service name "
            "or error message..."
        )

    )

    hours = periods[period]

    data = get_telemetry(

        hours,

        service_id,

        outcome,

        search

    )

    summary = data["summary"]

    total = summary["total"]

    successful = summary["successful"]

    unsuccessful = (

        summary["failed"]
        + summary["timeouts"]

    )

    success_rate = (

        successful / total * 100

        if total else None

    )

    st.divider()

    # Telemetry KPIs

    show_kpis([

        (
            "Total Executions",
            f"{total:,}",
            BLUE
        ),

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
            "Success Rate",

            f"{success_rate:.2f}%"
            if success_rate is not None
            else "N/A",

            GREEN
            if success_rate is not None
            and success_rate >= 95
            else AMBER
        )

    ])

    show_kpis([

        (
            "Failed",
            f'{summary["failed"]:,}',
            RED
        ),

        (
            "Timeouts",
            f'{summary["timeouts"]:,}',
            AMBER
        ),

        (
            "Average Duration",

            format_ms(
                summary["average_duration"]
            ),

            BLUE
        ),

        (
            "Maximum Duration",

            format_ms(
                summary["maximum_duration"]
            ),

            AMBER
        )

    ])

    st.caption(

        "KPIs reflect the current filters. "
        "95% is an illustrative success-rate "
        "colour threshold."

    )

    st.divider()

    tab1, tab2, tab3, tab4 = st.tabs([

        "Execution Logs",

        "Diagnostics",

        "Execution Investigation",

        "Worker Logs"

    ])

    with tab1:

        render_logs(
            data["logs"],
            total
        )

    with tab2:

        render_diagnostics(
            data,
            hours
        )

    with tab3:

        render_investigation(
            data["logs"]
        )

    with tab4:

        render_worker_logs()

    st.divider()

    st.caption(

        "SENTINEL 2.0 | Operational Observability | "
        "All service telemetry is simulated."

    )
