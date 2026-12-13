
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from components.ui import metric_card

from database.portfolio_queries import (
    get_portfolio_snapshot
)

from database.percentile_queries import (
    summarise_latency
)

from database.reliability_queries import (
    assess_slo,
    SERVICE_OBJECTIVES
)


# ==========================================
# DESIGN CONSTANTS
# ==========================================

BLUE = "#38BDF8"
GREEN = "#4ADE80"
AMBER = "#FBBF24"
RED = "#F87171"
PURPLE = "#A78BFA"

STATUS_COLORS = {

    "Healthy": GREEN,
    "Degraded": AMBER,
    "Critical": RED,
    "Unknown": "#94A3B8"

}


# ==========================================
# REUSABLE DISPLAY FUNCTIONS
# ==========================================

def format_ms(value):

    if pd.isna(value):
        return "N/A"

    return f"{value:,.0f} ms"


def format_pct(value):

    if pd.isna(value):
        return "N/A"

    return f"{value:.2f}%"


def show_kpis(items):

    columns = st.columns(len(items))

    for column, item in zip(columns, items):

        label, value, color = item

        with column:

            metric_card(label, value, color)


def show_chart(fig, key):

    fig.update_layout(

        template="plotly_dark",

        paper_bgcolor="#0B1120",

        plot_bgcolor="#151F30",

        font=dict(color="#CBD5E1"),

        margin=dict(
            l=20, r=20, t=35, b=20
        ),

        legend=dict(
            orientation="h",
            y=1.15
        ),

        hoverlabel=dict(
            bgcolor="#151F30"
        )

    )

    st.plotly_chart(
        fig,
        width="stretch",
        theme=None,
        key=key
    )


# ==========================================
# CALCULATE EXECUTION SUCCESS RATE
# ==========================================

def success_rate(executions):

    if executions.empty:
        return None

    return (
        executions["execution_status"]
        .eq("Success")
        .mean() * 100
    )


# ==========================================
# SERVICE LEVEL PERFORMANCE REPORT
# ==========================================

def build_service_report(registry, health, executions):

    results = []

    for _, service in registry.iterrows():

        service_id = service["service_id"]

        service_health = health[
            health["service_id"] == service_id
        ]

        service_exec = executions[
            executions["service_id"] == service_id
        ]

        total = len(service_exec)

        successful = int(
            service_exec["execution_status"]
            .eq("Success")
            .sum()
        )

        unsuccessful = total - successful

        rate = success_rate(service_exec)

        latency = summarise_latency(

            service_health["latency_ms"]
            .dropna()
            .tolist()

        )

        target = SERVICE_OBJECTIVES.get(
            service["service_type"]
        )

        assessment = assess_slo(
            total,
            unsuccessful,
            target
        )

        results.append({

            "service_id": service_id,

            "service_name": service["service_name"],

            "service_type": service["service_type"],

            "current_status": service["health_status"],

            "total_executions": total,

            "successful_executions": successful,

            "unsuccessful_executions": unsuccessful,

            "success_rate": rate,

            **latency,

            **assessment

        })

    return pd.DataFrame(results)


# ==========================================
# HISTORICAL LATENCY CHART
# ==========================================

def show_latency_trend(health, start, end, key):

    valid = health.dropna(
        subset=["latency_ms"]
    ).copy()

    if valid.empty:

        st.info("No latency measurements available.")

        return

    valid["hour"] = (
        valid["recorded_at"].dt.floor("h")
    )

    trend = valid.groupby("hour")["latency_ms"].agg(

        Average="mean",

        P50="median",

        P95=lambda x: x.quantile(0.95),

        P99=lambda x: x.quantile(0.99)

    )

    # Preserve gaps where telemetry is unavailable

    timeline = pd.date_range(

        start=pd.Timestamp(start).floor("h"),

        end=pd.Timestamp(end).floor("h"),

        freq="h"

    )

    trend = trend.reindex(timeline)

    fig = go.Figure()

    colors = {

        "Average": BLUE,
        "P50": GREEN,
        "P95": AMBER,
        "P99": RED

    }

    for metric, color in colors.items():

        fig.add_trace(

            go.Scatter(

                x=trend.index,

                y=trend[metric],

                name=metric,

                mode="lines+markers",

                marker=dict(size=3),

                line=dict(
                    color=color,
                    width=2
                ),

                connectgaps=False,

                hovertemplate=(
                    "%{y:,.0f} ms<extra>"
                    + metric
                    + "</extra>"
                )

            )

        )

    fig.update_layout(

        height=380,

        xaxis_title="Time (UTC)",

        yaxis_title="Latency (ms)",

        hovermode="x unified"

    )

    show_chart(fig, key)


# ==========================================
# EXECUTION SUCCESS RATE TREND
# ==========================================

def show_success_trend(
    executions, start, end, key, target=None
):

    if executions.empty:

        st.info("No execution data available.")

        return

    data = executions.copy()

    data["hour"] = (
        data["executed_at"].dt.floor("h")
    )

    data["success"] = (
        data["execution_status"].eq("Success")
    )

    trend = (
        data.groupby("hour")["success"].mean() * 100
    )

    timeline = pd.date_range(

        start=pd.Timestamp(start).floor("h"),

        end=pd.Timestamp(end).floor("h"),

        freq="h"

    )

    trend = trend.reindex(timeline)

    fig = go.Figure()

    fig.add_trace(

        go.Scatter(

            x=trend.index,

            y=trend.values,

            name="Success rate",

            mode="lines+markers",

            marker=dict(size=3),

            line=dict(
                color=GREEN,
                width=2
            ),

            connectgaps=False,

            hovertemplate="%{y:.2f}%<extra></extra>"

        )

    )

    if target is not None:

        fig.add_hline(

            y=target,

            line_dash="dash",

            line_color=AMBER,

            annotation_text=f"SLO: {target}%"

        )

    fig.update_layout(

        height=320,

        xaxis_title="Time (UTC)",

        yaxis_title="Success rate (%)",

        yaxis=dict(range=[0, 105])

    )

    show_chart(fig, key)


# ==========================================
# TAB 1 - PERFORMANCE
# ==========================================

def render_performance(
    registry, health, executions, start, end
):

    st.subheader("Historical Latency")

    latency = summarise_latency(

        health["latency_ms"]
        .dropna()
        .tolist()

    )

    show_kpis([

        (
            "Average",
            format_ms(latency["average_latency_ms"]),
            BLUE
        ),

        (
            "P50 Latency",
            format_ms(latency["p50_latency_ms"]),
            GREEN
        ),

        (
            "P95 Latency",
            format_ms(latency["p95_latency_ms"]),
            AMBER
        ),

        (
            "P99 Latency",
            format_ms(latency["p99_latency_ms"]),
            RED
        )

    ])

    st.caption(
        f'Latency samples: {latency["sample_count"]:,}'
    )

    show_latency_trend(
        health, start, end, "portfolio_latency"
    )

    st.divider()

    st.subheader("Execution Success Rate Trend")

    show_success_trend(
        executions, start, end, "portfolio_success"
    )

    st.divider()

    st.subheader("Current Service Response Time")

    current = registry.dropna(
        subset=["latency_ms"]
    ).sort_values("latency_ms")

    if not current.empty:

        fig = px.bar(

            current,

            x="latency_ms",

            y="service_name",

            orientation="h",

            color="health_status",

            color_discrete_map=STATUS_COLORS,

            labels={

                "latency_ms": "Latency (ms)",

                "service_name": "Service",

                "health_status": "Status"

            }

        )

        fig.update_layout(height=370)

        fig.update_yaxes(automargin=True)

        show_chart(fig, "current_latency")

    else:

        st.info("No current latency measurements.")

    st.divider()

    st.subheader("Current Service Registry")

    display = registry[[

        "service_name",

        "service_type",

        "health_status",

        "latency_ms",

        "owner",

        "recorded_at"

    ]].rename(columns={

        "service_name": "Service",

        "service_type": "Type",

        "health_status": "Latest status",

        "latency_ms": "Latency (ms)",

        "owner": "Owner",

        "recorded_at": "Last check (UTC)"

    })

    st.dataframe(display, hide_index=True)


# ==========================================
# TAB 2 - SLO AND RELIABILITY
# ==========================================

def render_reliability(report):

    st.subheader("Service Level Objectives")

    met = int(
        report["slo_status"].eq("Met").sum()
    )

    breached = int(
        report["slo_status"].eq("Breached").sum()
    )

    unassessed = len(report) - met - breached

    show_kpis([

        ("SLO Met", met, GREEN),

        ("SLO Breached", breached, RED),

        ("Not Assessed", unassessed, AMBER)

    ])

    st.caption(
        "Internal demonstration targets, "
        "not contractual service-level agreements."
    )

    comparison = report.dropna(

        subset=["success_rate", "slo_target"]

    ).sort_values("success_rate")

    if not comparison.empty:

        fig = go.Figure()

        fig.add_trace(

            go.Bar(

                x=comparison["success_rate"],

                y=comparison["service_name"],

                orientation="h",

                name="Actual success rate",

                marker_color=[

                    GREEN if status == "Met"
                    else RED

                    for status in comparison["slo_status"]

                ],

                hovertemplate=(
                    "%{x:.2f}%<extra></extra>"
                )

            )

        )

        fig.add_trace(

            go.Scatter(

                x=comparison["slo_target"],

                y=comparison["service_name"],

                mode="markers",

                name="SLO target",

                marker=dict(

                    color="white",

                    symbol="diamond",

                    size=11

                ),

                hovertemplate=(
                    "Target: %{x:.2f}%<extra></extra>"
                )

            )

        )

        fig.update_layout(

            height=380,

            xaxis_title="Success rate (%)",

            xaxis=dict(range=[0, 105])

        )

        fig.update_yaxes(automargin=True)

        show_chart(fig, "slo_comparison")

    else:

        st.info("Insufficient data for SLO comparison.")

    st.divider()

    st.subheader("Error Budget Consumption")

    budget = report.dropna(

        subset=["error_budget_consumed_pct"]

    ).sort_values("error_budget_consumed_pct")

    if not budget.empty:

        fig = px.bar(

            budget,

            x="error_budget_consumed_pct",

            y="service_name",

            orientation="h",

            color="slo_status",

            color_discrete_map={

                "Met": GREEN,

                "Breached": RED

            },

            labels={

                "error_budget_consumed_pct":
                    "Budget consumed (%)",

                "service_name": "Service",

                "slo_status": "Assessment"

            }

        )

        fig.add_vline(

            x=100,

            line_dash="dash",

            line_color="white",

            annotation_text="Budget limit"

        )

        fig.update_layout(height=370)

        fig.update_yaxes(automargin=True)

        show_chart(fig, "error_budget")

    else:

        st.info("No error budget measurements.")

    st.divider()

    st.subheader("Reliability Assessment")

    display = report[[

        "service_name",

        "total_executions",

        "success_rate",

        "slo_target",

        "slo_status",

        "allowed_failures",

        "remaining_error_budget",

        "burn_rate"

    ]].copy()

    display["success_rate"] = (
        display["success_rate"].map(format_pct)
    )

    display["slo_target"] = (
        display["slo_target"].map(format_pct)
    )

    display = display.rename(columns={

        "service_name": "Service",

        "total_executions": "Executions",

        "success_rate": "Actual success",

        "slo_target": "Target",

        "slo_status": "Assessment",

        "allowed_failures": "Allowed failures",

        "remaining_error_budget": "Remaining budget",

        "burn_rate": "Burn rate (x)"

    })

    st.dataframe(display, hide_index=True)


# ==========================================
# TAB 3 - INDIVIDUAL SERVICE DRILL-DOWN
# ==========================================

def render_drilldown(
    registry, health, executions, report, start, end
):

    st.subheader("Individual Service Investigation")

    selected = st.selectbox(

        "Select service to investigate",

        registry["service_name"].tolist(),

        key="drilldown_service"

    )

    service = registry[

        registry["service_name"] == selected

    ].iloc[0]

    service_id = service["service_id"]

    selected_health = health[

        health["service_id"] == service_id

    ]

    selected_exec = executions[

        executions["service_id"] == service_id

    ]

    metrics = report[

        report["service_id"] == service_id

    ].iloc[0]

    st.divider()

    st.subheader(selected)

    st.caption(

        f'Type: {service["service_type"]} | '

        f'Owner: {service["owner"]} | '

        f'Environment: {service["environment"]}'

    )

    status = service["health_status"]

    show_kpis([

        (
            "Latest Health",
            status,
            STATUS_COLORS.get(status, BLUE)
        ),

        (
            "Success Rate",
            format_pct(metrics["success_rate"]),
            GREEN
        ),

        (
            "P95 Latency",
            format_ms(metrics["p95_latency_ms"]),
            AMBER
        ),

        (
            "SLO Status",
            metrics["slo_status"],
            GREEN if metrics["slo_status"] == "Met"
            else RED if metrics["slo_status"] == "Breached"
            else AMBER
        )

    ])

    st.divider()

    st.subheader("Service Latency History")

    show_latency_trend(

        selected_health,

        start,

        end,

        "drilldown_latency"

    )

    st.subheader("Service Success Rate")

    target = metrics["slo_target"]

    if pd.isna(target):

        target = None

    show_success_trend(

        selected_exec,

        start,

        end,

        "drilldown_success",

        target=target

    )

    st.divider()

    st.subheader("Recent Service Executions")

    display = selected_exec.sort_values(

        "executed_at",

        ascending=False

    ).head(100)

    st.dataframe(

        display[[

            "executed_at",

            "execution_status",

            "duration_ms",

            "error_message"

        ]],

        hide_index=True

    )

    st.subheader("Recent Health Checks")

    st.dataframe(

        selected_health.sort_values(

            "recorded_at",

            ascending=False

        ).head(100)[[

            "recorded_at",

            "health_status",

            "latency_ms"

        ]],

        hide_index=True

    )


# ==========================================
# TAB 4 - DEPENDENCY MONITORING
# ==========================================

def render_dependencies(
    dependencies, full_registry, filtered_registry
):

    st.subheader("Service Dependencies")

    st.caption(

        "Simulated direct dependencies. "

        "An unhealthy upstream service indicates "

        "potential impact, not confirmed causation."

    )

    selected_ids = filtered_registry[
        "service_id"
    ].tolist()

    data = dependencies[

        dependencies["dependent_service_id"]
        .isin(selected_ids)

        |

        dependencies["upstream_service_id"]
        .isin(selected_ids)

    ].copy()

    if data.empty:

        st.info("No registered dependencies match.")

        return

    status_lookup = full_registry.set_index(

        "service_id"

    )["health_status"]

    data["upstream_status"] = (

        data["upstream_service_id"]
        .map(status_lookup)
        .fillna("Unknown")

    )

    data["dependent_status"] = (

        data["dependent_service_id"]
        .map(status_lookup)
        .fillna("Unknown")

    )

    def assess_impact(status):

        if status in ("Critical", "Degraded"):

            return "Potential impact"

        elif status == "Healthy":

            return "No upstream warning"

        return "Unknown"

    data["impact"] = (

        data["upstream_status"].map(assess_impact)

    )

    impacted = data.loc[

        data["impact"] == "Potential impact",

        "dependent_service_id"

    ].nunique()

    show_kpis([

        ("Dependencies", len(data), BLUE),

        ("Potentially Impacted", impacted, AMBER)

    ])

    st.divider()

    for _, dependency in data.iterrows():

        with st.container(border=True):

            st.markdown(

                f'**{dependency["upstream_service"]}**'

                f' → **{dependency["dependent_service"]}**'

            )

            st.caption(

                f'Upstream: {dependency["upstream_status"]}'

                f' | Dependent: '

                f'{dependency["dependent_status"]}'

            )

            if dependency["impact"] == "Potential impact":

                st.warning(

                    "Investigate upstream service "

                    "before troubleshooting downstream."

                )

            elif dependency["impact"] == "Unknown":

                st.info("Upstream health is unknown.")

            else:

                st.success("No upstream warning reported.")

    st.divider()

    st.dataframe(

        data[[

            "upstream_service",

            "upstream_status",

            "dependent_service",

            "dependent_status",

            "impact"

        ]],

        hide_index=True

    )


# ==========================================
# TAB 5 - FAILURE AND ERROR ANALYSIS
# ==========================================

def render_errors(executions):

    st.subheader("Failure Investigation")

    failures = executions[

        executions["execution_status"]
        .isin(["Failed", "Timeout"])

    ].copy()

    failed_count = int(

        failures["execution_status"].eq("Failed").sum()

    )

    timeout_count = int(

        failures["execution_status"].eq("Timeout").sum()

    )

    failure_rate = (

        len(failures) / len(executions) * 100

        if not executions.empty

        else None

    )

    show_kpis([

        ("Unsuccessful", len(failures), RED),

        ("Failed", failed_count, RED),

        ("Timeouts", timeout_count, AMBER),

        ("Failure Rate", format_pct(failure_rate), AMBER)

    ])

    if failures.empty:

        st.info(

            "No failed or timed-out executions "

            "in the selected reporting period."

        )

        return

    failures["error_message"] = (

        failures["error_message"]

        .fillna("Unspecified error")

        .replace("", "Unspecified error")

    )

    st.divider()

    st.subheader("Execution Failure Distribution")

    breakdown = (

        failures["execution_status"]

        .value_counts()

        .rename_axis("Result")

        .reset_index(name="Count")

    )

    fig = px.pie(

        breakdown,

        names="Result",

        values="Count",

        hole=0.65,

        color="Result",

        color_discrete_map={

            "Failed": RED,

            "Timeout": AMBER

        }

    )

    fig.update_layout(height=300)

    show_chart(fig, "error_distribution")

    st.subheader("Most Frequent Errors")

    errors = (

        failures.groupby("error_message")

        .size()

        .reset_index(name="Count")

        .sort_values("Count")

    )

    fig = px.bar(

        errors,

        x="Count",

        y="error_message",

        orientation="h",

        color_discrete_sequence=[RED],

        labels={"error_message": "Error"}

    )

    fig.update_layout(height=350)

    fig.update_yaxes(automargin=True)

    show_chart(fig, "error_frequency")

    st.subheader("Failures by Service")

    service_errors = (

        failures.groupby("service_name")

        .size()

        .reset_index(name="Failures")

        .sort_values("Failures")

    )

    fig = px.bar(

        service_errors,

        x="Failures",

        y="service_name",

        orientation="h",

        color_discrete_sequence=[AMBER]

    )

    fig.update_layout(height=350)

    fig.update_yaxes(automargin=True)

    show_chart(fig, "errors_by_service")

    st.divider()

    st.subheader("Execution Error Log")

    search = st.text_input(

        "Search error messages",

        placeholder="e.g. authentication or timeout"

    )

    if search:

        failures = failures[

            failures["error_message"].str.contains(

                search,

                case=False,

                regex=False,

                na=False

            )

        ]

    st.dataframe(

        failures.sort_values(

            "executed_at",

            ascending=False

        )[[

            "executed_at",

            "service_name",

            "execution_status",

            "duration_ms",

            "error_message"

        ]],

        hide_index=True

    )

    st.download_button(

        "Download Filtered Error Logs",

        data=failures.to_csv(index=False),

        file_name="sentinel_error_logs.csv",

        mime="text/csv"

    )


# ==========================================
# MAIN PORTFOLIO HEALTH PAGE
# ==========================================

def render():

    st.title("Portfolio Health")

    st.caption(

        "Service reliability, performance intelligence "

        "and operational investigation."

    )

    st.caption(

        "Development Environment | Synthetic Telemetry"

    )

    st.button("Refresh Portfolio")

    st.divider()

    # --------------------------------------
    # REPORTING PERIOD
    # --------------------------------------

    periods = {

        "Last 24 Hours": 24,

        "Last 7 Days": 168,

        "Last 30 Days": 720

    }

    selected_period = st.selectbox(

        "Reporting Period",

        list(periods.keys()),

        index=1

    )

    snapshot = get_portfolio_snapshot(

        periods[selected_period]

    )

    registry = snapshot["registry"]

    if registry.empty:

        st.warning("No registered services found.")

        return

    # --------------------------------------
    # SERVICE FILTERS
    # --------------------------------------

    col1, col2 = st.columns(2)

    with col1:

        service_type = st.selectbox(

            "Service Type",

            ["All"] + sorted(

                registry["service_type"]

                .unique()

                .tolist()

            )

        )

    with col2:

        current_status = st.selectbox(

            "Current Health Status",

            [

                "All",

                "Healthy",

                "Degraded",

                "Critical",

                "Unknown"

            ]

        )

    filtered_registry = registry.copy()

    if service_type != "All":

        filtered_registry = filtered_registry[

            filtered_registry["service_type"]

            == service_type

        ]

    if current_status != "All":

        filtered_registry = filtered_registry[

            filtered_registry["health_status"]

            == current_status

        ]

    if filtered_registry.empty:

        st.info("No services match the filters.")

        return

    selected_services = st.multiselect(

        "Services — leave empty for all matching services",

        filtered_registry["service_name"].tolist()

    )

    if selected_services:

        filtered_registry = filtered_registry[

            filtered_registry["service_name"]

            .isin(selected_services)

        ]

    ids = filtered_registry["service_id"].tolist()

    # Apply filters to historical records

    health = snapshot["health"]

    health = health[health["service_id"].isin(ids)]

    executions = snapshot["executions"]

    executions = executions[

        executions["service_id"].isin(ids)

    ]

    start = snapshot["start_time"]

    end = snapshot["end_time"]

    # --------------------------------------
    # CALCULATE PORTFOLIO METRICS
    # --------------------------------------

    report = build_service_report(

        filtered_registry,

        health,

        executions

    )

    latency = summarise_latency(

        health["latency_ms"]

        .dropna()

        .tolist()

    )

    rate = success_rate(executions)

    breached = int(

        report["slo_status"].eq("Breached").sum()

    )

    healthy_rate = (

        health["health_status"].eq("Healthy").mean()

        * 100

        if not health.empty

        else None

    )

    st.divider()

    show_kpis([

        ("Services", len(filtered_registry), BLUE),

        ("Executions", f"{len(executions):,}", BLUE),

        (
            "Success Rate",

            format_pct(rate),

            GREEN if rate is not None and rate >= 95

            else AMBER

        ),

        ("SLO Breaches", breached, RED)

    ])

    show_kpis([

        (
            "Healthy Check Rate",

            format_pct(healthy_rate),

            GREEN

        ),

        (
            "P95 Latency",

            format_ms(latency["p95_latency_ms"]),

            AMBER

        ),

        (
            "P99 Latency",

            format_ms(latency["p99_latency_ms"]),

            RED

        )

    ])

    st.caption(

        "Historical metrics use the selected reporting "

        "period. Current status filters use each service's "

        "latest recorded health check."

    )

    st.caption(

        f"Health checks: {len(health):,} | "

        f"Execution logs: {len(executions):,} | "

        f"From {start:%Y-%m-%d %H:%M} "

        f"to {end:%Y-%m-%d %H:%M} UTC"

    )

    st.divider()

    # --------------------------------------
    # INVESTIGATION WORKSPACE
    # --------------------------------------

    tab1, tab2, tab3, tab4, tab5 = st.tabs([

        "Performance",

        "Reliability",

        "Service Drill-down",

        "Dependencies",

        "Error Analysis"

    ])

    with tab1:

        render_performance(

            filtered_registry,

            health,

            executions,

            start,

            end

        )

    with tab2:

        render_reliability(report)

    with tab3:

        render_drilldown(

            filtered_registry,

            health,

            executions,

            report,

            start,

            end

        )

    with tab4:

        render_dependencies(

            snapshot["dependencies"],

            registry,

            filtered_registry

        )

    with tab5:

        render_errors(executions)

    st.divider()

    st.caption(

        "SENTINEL 2.0 | Portfolio Intelligence | "

        "All operational data is simulated."

    )
