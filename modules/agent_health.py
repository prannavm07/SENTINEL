
import streamlit as st
import pandas as pd
import plotly.express as px

from components.ui import metric_card
from database.identity_queries import get_agent_data
from database.percentile_queries import summarise_latency
from database.reliability_queries import SERVICE_OBJECTIVES


# ==========================================
# DESIGN CONSTANTS
# ==========================================

BLUE = "#38BDF8"
GREEN = "#4ADE80"
AMBER = "#FBBF24"
RED = "#F87171"
PURPLE = "#A78BFA"
GREY = "#94A3B8"

AGENT_SLO = SERVICE_OBJECTIVES["AI Agent"]

OUTCOME_COLORS = {
    "Success": GREEN,
    "Failed": RED,
    "Timeout": AMBER
}


# ==========================================
# REUSABLE DISPLAY FUNCTIONS
# ==========================================

def show_kpis(items):

    columns = st.columns(len(items))

    for column, item in zip(columns, items):

        with column:
            metric_card(*item)


def format_ms(value):

    return (
        f"{value:,.0f} ms"
        if pd.notna(value)
        else "N/A"
    )


def format_pct(value):

    return (
        f"{value:.2f}%"
        if pd.notna(value)
        else "N/A"
    )


def show_chart(fig, key, height=380):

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
            t=40,
            b=70
        ),

        height=height,

        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.20,
            xanchor="center",
            x=0.5
        ),

        hoverlabel=dict(
            bgcolor="#151F30",
            font_color="#F1F5F9"
        )

    )

    st.plotly_chart(

        fig,

        theme=None,

        width="stretch",

        key=key

    )


# ==========================================
# AGENT SUCCESS RATE TREND
# ==========================================

def render_success_trend(profiles, data, hours):

    st.subheader("Agent Success Rate Trend")

    if data.empty:

        st.info("No execution records available.")

        return

    trend = data.copy()

    # Dynamic time aggregation

    frequency = "h" if hours == 24 else "D"

    trend["period"] = (

        trend["executed_at"].dt.floor(frequency)

    )

    trend["success"] = (

        trend["execution_status"].eq("Success")

    )

    # Calculate execution counts

    aggregated = trend.groupby(

        ["period", "service_name"]

    ).agg(

        executions=("success", "size"),

        successful=("success", "sum")

    ).reset_index()

    aggregated["success_rate"] = (

        aggregated["successful"]

        / aggregated["executions"] * 100

    )

    # ======================================
    # PRESERVE MISSING TELEMETRY PERIODS
    # ======================================

    end = pd.Timestamp.now(tz="UTC")

    start = end - pd.Timedelta(hours=hours)

    timeline = pd.date_range(

        start=start.floor(frequency),

        end=end.floor(frequency),

        freq=frequency

    )

    index = pd.MultiIndex.from_product(

        [
            timeline,
            profiles["service_name"].tolist()
        ],

        names=[
            "period",
            "service_name"
        ]

    )

    aggregated = (

        aggregated

        .set_index(["period", "service_name"])

        .reindex(index)

        .reset_index()

    )

    # ======================================
    # BUILD INTERACTIVE PLOTLY CHART
    # ======================================

    fig = px.line(

        aggregated,

        x="period",

        y="success_rate",

        color="service_name",

        markers=True,

        color_discrete_sequence=[
            BLUE,
            PURPLE
        ],

        hover_data={

            "executions": True,

            "successful": True,

            "success_rate": ":.2f"

        },

        labels={

            "period": "Time (UTC)",

            "success_rate": "Success Rate (%)",

            "service_name": "Agent",

            "executions": "Total Executions",

            "successful": "Successful Executions"

        }

    )

    fig.update_traces(

        line=dict(width=2.5),

        marker=dict(size=6),

        connectgaps=False

    )

    # SLO reference line

    fig.add_hline(

        y=AGENT_SLO,

        line_dash="dash",

        line_color=AMBER,

        line_width=1.5,

        annotation_text=f"SLO Target: {AGENT_SLO}%",

        annotation_position="top left",

        annotation_font_color=AMBER

    )

    fig.update_yaxes(

        range=[0, 105],

        ticksuffix="%",

        gridcolor="#263244"

    )

    fig.update_xaxes(

        gridcolor="#263244",

        tickformat=(
            "%H:%M"
            if hours == 24
            else "%d %b"
        )

    )

    fig.update_layout(

        hovermode="x unified"

    )

    st.caption(

        "Hourly aggregation"
        if hours == 24
        else "Daily aggregation"

    )

    show_chart(

        fig,

        "agent_success_trend",

        height=420

    )

    st.caption(

        "Missing telemetry is displayed as gaps. "
        "The first and latest time periods may be incomplete. "
        "The SLO is a synthetic demonstration target."

    )


# ==========================================
# TAB 1 - AGENT PERFORMANCE
# ==========================================

def render_performance(profiles, data, hours):

    st.subheader("Agent Registry")

    st.dataframe(

        profiles[[

            "service_name",

            "health_status",

            "model_name",

            "model_version",

            "owner"

        ]].rename(columns={

            "service_name": "Agent",

            "health_status": "Latest Health",

            "model_name": "Model",

            "model_version": "Version",

            "owner": "Owner"

        }),

        hide_index=True,

        width="stretch"

    )

    st.divider()

    if data.empty:

        st.info(
            "No executions in the selected period."
        )

        return

    # ======================================
    # LATENCY PERCENTILES
    # ======================================

    st.subheader("Execution Performance")

    latency = summarise_latency(

        data["duration_ms"].dropna().tolist()

    )

    show_kpis([

        (
            "Average Duration",
            format_ms(latency["average_latency_ms"]),
            BLUE
        ),

        (
            "P50 Duration",
            format_ms(latency["p50_latency_ms"]),
            GREEN
        ),

        (
            "P95 Duration",
            format_ms(latency["p95_latency_ms"]),
            AMBER
        ),

        (
            "P99 Duration",
            format_ms(latency["p99_latency_ms"]),
            RED
        )

    ])

    st.caption(

        f'Latency samples: '
        f'{latency["sample_count"]:,}'

    )

    st.divider()

    # ======================================
    # SUCCESS RATE TREND
    # ======================================

    render_success_trend(

        profiles,

        data,

        hours

    )

    st.divider()

    # ======================================
    # EXECUTION OUTCOMES
    # ======================================

    st.subheader("Execution Outcomes")

    outcomes = (

        data.groupby([

            "service_name",

            "execution_status"

        ])

        .size()

        .reset_index(name="executions")

    )

    fig = px.bar(

        outcomes,

        x="executions",

        y="service_name",

        orientation="h",

        color="execution_status",

        color_discrete_map=OUTCOME_COLORS,

        category_orders={

            "execution_status": [
                "Success",
                "Failed",
                "Timeout"
            ]

        },

        labels={

            "service_name": "Agent",

            "executions": "Executions",

            "execution_status": "Outcome"

        },

        text_auto=True

    )

    fig.update_layout(

        barmode="stack"

    )

    fig.update_yaxes(

        automargin=True

    )

    show_chart(fig, "agent_outcomes")

    st.divider()

    # ======================================
    # AGENT PERFORMANCE COMPARISON
    # ======================================

    st.subheader("Agent Performance Comparison")

    comparison = data.copy()

    comparison["success"] = (

        comparison["execution_status"]
        .eq("Success")

    )

    comparison = comparison.groupby(

        "service_name"

    ).agg(

        executions=("success", "size"),

        successful=("success", "sum"),

        average_duration=("duration_ms", "mean"),

        p95_duration=(
            "duration_ms",
            lambda x: x.quantile(0.95)
        ),

        p99_duration=(
            "duration_ms",
            lambda x: x.quantile(0.99)
        )

    ).reset_index()

    comparison["success_rate"] = (

        comparison["successful"]

        / comparison["executions"] * 100

    )

    comparison["slo_status"] = (

        comparison["success_rate"].apply(

            lambda rate:

            "Met" if rate >= AGENT_SLO

            else "Breached"

        )

    )

    fig = px.bar(

        comparison,

        x="p95_duration",

        y="service_name",

        orientation="h",

        color_discrete_sequence=[AMBER],

        labels={

            "p95_duration": "P95 Duration (ms)",

            "service_name": "Agent"

        }

    )

    fig.update_yaxes(automargin=True)

    st.caption("P95 latency comparison")

    show_chart(fig, "agent_latency_comparison")

    display = comparison.rename(columns={

        "service_name": "Agent",

        "executions": "Executions",

        "successful": "Successful",

        "success_rate": "Success Rate (%)",

        "average_duration": "Average (ms)",

        "p95_duration": "P95 (ms)",

        "p99_duration": "P99 (ms)",

        "slo_status": "SLO Status"

    }).round(2)

    st.dataframe(

        display,

        hide_index=True,

        width="stretch"

    )


# ==========================================
# TAB 2 - MODEL & TOKEN USAGE
# ==========================================

def render_usage(profiles, data, hours):

    st.subheader("Model Usage & Cost Intelligence")

    st.caption(

        "Reproducible synthetic token estimates. "
        "Not actual provider billing data."

    )

    # ======================================
    # MODEL REGISTRY
    # ======================================

    st.dataframe(

        profiles[[

            "service_name",

            "model_name",

            "model_version",

            "input_rate_gbp",

            "output_rate_gbp"

        ]].rename(columns={

            "service_name": "Agent",

            "model_name": "Model",

            "model_version": "Version",

            "input_rate_gbp": "Input £ / Million",

            "output_rate_gbp": "Output £ / Million"

        }),

        hide_index=True,

        width="stretch"

    )

    if data.empty:

        st.info("No execution records available.")

        return

    usage = data.dropna(

        subset=["estimated_cost_gbp"]

    ).copy()

    if usage.empty:

        st.info(
            "No successful executions to estimate."
        )

        return

    # ======================================
    # TOKEN & COST KPIS
    # ======================================

    input_total = int(

        usage["input_tokens"].sum()

    )

    output_total = int(

        usage["output_tokens"].sum()

    )

    total_tokens = input_total + output_total

    estimated_cost = usage[

        "estimated_cost_gbp"

    ].sum()

    st.divider()

    show_kpis([

        (
            "Input Tokens",
            f"{input_total:,}",
            BLUE
        ),

        (
            "Output Tokens",
            f"{output_total:,}",
            PURPLE
        ),

        (
            "Total Tokens",
            f"{total_tokens:,}",
            BLUE
        ),

        (
            "Estimated Cost",
            f"£{estimated_cost:,.2f}",
            GREEN
        )

    ])

    st.caption(

        f"Estimated cost per successful execution: "

        f"£{estimated_cost / len(usage):.4f}"

    )

    st.divider()

    # ======================================
    # TOKEN CONSUMPTION TREND
    # ======================================

    st.subheader("Token Consumption Trend")

    frequency = "h" if hours == 24 else "D"

    usage["period"] = (

        usage["executed_at"].dt.floor(frequency)

    )

    trend = usage.groupby("period")[[

        "input_tokens",

        "output_tokens"

    ]].sum().reset_index()

    trend = trend.rename(columns={

        "input_tokens": "Input Tokens",

        "output_tokens": "Output Tokens"

    })

    fig = px.bar(

        trend,

        x="period",

        y=[
            "Input Tokens",
            "Output Tokens"
        ],

        color_discrete_sequence=[
            BLUE,
            PURPLE
        ],

        labels={

            "period": "Time (UTC)",

            "value": "Estimated Tokens",

            "variable": "Token Type"

        }

    )

    fig.update_layout(

        barmode="stack",

        hovermode="x unified"

    )

    show_chart(fig, "agent_token_usage")

    st.divider()

    # ======================================
    # ESTIMATED COST BY AGENT
    # ======================================

    st.subheader("Estimated Cost by Agent")

    costs = (

        usage.groupby("service_name")[

            "estimated_cost_gbp"

        ].sum().reset_index()

    )

    fig = px.bar(

        costs,

        x="estimated_cost_gbp",

        y="service_name",

        orientation="h",

        color_discrete_sequence=[BLUE],

        text_auto=".2f",

        labels={

            "estimated_cost_gbp":
                "Estimated Cost (£)",

            "service_name": "Agent"

        }

    )

    fig.update_yaxes(

        automargin=True

    )

    fig.update_xaxes(

        tickprefix="£"

    )

    show_chart(fig, "agent_costs")

    st.divider()

    # ======================================
    # DAILY / HOURLY COST TREND
    # ======================================

    st.subheader("Estimated Cost Trend")

    cost_trend = (

        usage.groupby([

            "period",

            "service_name"

        ])["estimated_cost_gbp"]

        .sum()

        .reset_index()

    )

    fig = px.bar(

        cost_trend,

        x="period",

        y="estimated_cost_gbp",

        color="service_name",

        color_discrete_sequence=[

            BLUE,

            PURPLE

        ],

        labels={

            "period": "Time (UTC)",

            "estimated_cost_gbp":
                "Estimated Cost (£)",

            "service_name": "Agent"

        }

    )

    fig.update_yaxes(

        tickprefix="£"

    )

    fig.update_layout(

        barmode="stack",

        hovermode="x unified"

    )

    show_chart(fig, "agent_cost_trend")

    st.divider()

    # ======================================
    # EXECUTION-LEVEL USAGE
    # ======================================

    st.subheader("Execution-level Usage")

    display = usage.sort_values(

        "executed_at",

        ascending=False

    )[[

        "executed_at",

        "service_name",

        "model_name",

        "input_tokens",

        "output_tokens",

        "estimated_cost_gbp"

    ]].rename(columns={

        "executed_at": "Timestamp (UTC)",

        "service_name": "Agent",

        "model_name": "Model",

        "input_tokens": "Input Tokens",

        "output_tokens": "Output Tokens",

        "estimated_cost_gbp": "Estimated Cost (£)"

    })

    st.dataframe(

        display.head(200),

        hide_index=True,

        width="stretch"

    )

    st.download_button(

        "Export Model Usage",

        display.to_csv(index=False),

        file_name="sentinel_agent_usage.csv",

        mime="text/csv"

    )

    st.caption(

        "Model metadata reflects current configured "
        "profiles, not historical deployment versions. "
        "Cost estimates exclude unsuccessful executions."

    )


# ==========================================
# TAB 3 - AGENT FAILURE INVESTIGATION
# ==========================================

def render_failures(data):

    st.subheader("Agent Failure Investigation")

    if data.empty:

        st.info("No execution records available.")

        return

    failures = data[

        data["execution_status"].isin([

            "Failed",

            "Timeout"

        ])

    ].copy()

    failed_count = int(

        failures["execution_status"]
        .eq("Failed")
        .sum()

    )

    timeout_count = int(

        failures["execution_status"]
        .eq("Timeout")
        .sum()

    )

    failure_rate = (

        len(failures) / len(data) * 100

    )

    # ======================================
    # FAILURE KPIS
    # ======================================

    show_kpis([

        (
            "Unsuccessful",
            len(failures),
            RED
        ),

        (
            "Failed",
            failed_count,
            RED
        ),

        (
            "Timeouts",
            timeout_count,
            AMBER
        ),

        (
            "Failure Rate",
            format_pct(failure_rate),
            AMBER
        )

    ])

    st.caption(

        f"Human review candidates: {len(failures)}. "
        "No human intervention tasks have been created yet."

    )

    if failures.empty:

        st.success(

            "No agent failures in this reporting period."

        )

        return

    failures["error_message"] = (

        failures["error_message"]

        .fillna("Unspecified error")

        .replace("", "Unspecified error")

    )

    st.divider()

    # ======================================
    # ERROR DISTRIBUTION
    # ======================================

    col1, col2 = st.columns(2)

    with col1:

        st.subheader("Failure Distribution")

        breakdown = (

            failures["execution_status"]

            .value_counts()

            .rename_axis("Outcome")

            .reset_index(name="Count")

        )

        fig = px.pie(

            breakdown,

            names="Outcome",

            values="Count",

            hole=0.65,

            color="Outcome",

            color_discrete_map=OUTCOME_COLORS

        )

        fig.update_traces(

            textposition="inside",

            textinfo="percent+label"

        )

        show_chart(

            fig,

            "agent_failure_distribution"

        )

    with col2:

        st.subheader("Failures by Agent")

        agent_errors = (

            failures.groupby("service_name")

            .size()

            .reset_index(name="Failures")

        )

        fig = px.bar(

            agent_errors,

            x="Failures",

            y="service_name",

            orientation="h",

            color_discrete_sequence=[RED],

            text_auto=True

        )

        fig.update_yaxes(

            automargin=True

        )

        show_chart(

            fig,

            "agent_failures_by_service"

        )

    st.divider()

    # ======================================
    # MOST FREQUENT ERRORS
    # ======================================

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

        text_auto=True,

        labels={

            "error_message": "Error Category",

            "Count": "Occurrences"

        }

    )

    fig.update_yaxes(

        automargin=True

    )

    show_chart(

        fig,

        "agent_failure_errors"

    )

    st.divider()

    # ======================================
    # SEARCHABLE ERROR LOG
    # ======================================

    st.subheader("Agent Execution Error Log")

    col1, col2 = st.columns(2)

    with col1:

        search = st.text_input(

            "Search Agent Errors",

            placeholder="Authentication, timeout, API..."

        )

    with col2:

        selected_result = st.selectbox(

            "Execution Result",

            [
                "All",
                "Failed",
                "Timeout"
            ],

            key="agent_failure_result"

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

    if selected_result != "All":

        failures = failures[

            failures["execution_status"]

            == selected_result

        ]

    display = failures.sort_values(

        "executed_at",

        ascending=False

    )[[

        "execution_id",

        "executed_at",

        "service_name",

        "execution_status",

        "duration_ms",

        "error_message"

    ]].rename(columns={

        "execution_id": "Execution ID",

        "executed_at": "Timestamp (UTC)",

        "service_name": "Agent",

        "execution_status": "Result",

        "duration_ms": "Duration (ms)",

        "error_message": "Error Message"

    })

    st.dataframe(

        display,

        hide_index=True,

        width="stretch"

    )

    st.caption(

        f"Matching execution errors: {len(display):,}"

    )

    st.download_button(

        "Export Agent Failures",

        display.to_csv(index=False),

        file_name="sentinel_agent_failures.csv",

        mime="text/csv"

    )


# ==========================================
# MAIN AGENT HEALTH PAGE
# ==========================================

def render():

    st.title("Agent Health")

    st.caption(

        "AI agent reliability, execution monitoring "

        "and model usage intelligence."

    )

    st.caption(

        "Development Environment | Synthetic AI Telemetry"

    )

    st.button("Refresh Agent Metrics")

    st.divider()

    # ======================================
    # REPORTING PERIOD
    # ======================================

    periods = {

        "Last 24 Hours": 24,

        "Last 7 Days": 168,

        "Last 30 Days": 720

    }

    col1, col2 = st.columns(2)

    with col1:

        period = st.selectbox(

            "Reporting Period",

            list(periods),

            index=1,

            key="agent_period"

        )

    hours = periods[period]

    snapshot = get_agent_data(hours)

    profiles = pd.DataFrame(

        snapshot["profiles"]

    )

    data = pd.DataFrame(

        snapshot["executions"]

    )

    if profiles.empty:

        st.info("No registered AI agent profiles.")

        return

    # ======================================
    # AGENT FILTER
    # ======================================

    with col2:

        selected = st.selectbox(

            "AI Agent",

            ["All"] + profiles["service_name"].tolist(),

            key="agent_selection"

        )

    if selected != "All":

        profiles = profiles[

            profiles["service_name"] == selected

        ].copy()

        if not data.empty:

            data = data[

                data["service_name"] == selected

            ].copy()

    # ======================================
    # DATA PREPARATION
    # ======================================

    if not data.empty:

        data["executed_at"] = pd.to_datetime(

            data["executed_at"],

            utc=True

        )

        data["duration_ms"] = pd.to_numeric(

            data["duration_ms"],

            errors="coerce"

        )

    # ======================================
    # OVERVIEW KPIS
    # ======================================

    total = len(data)

    successful = (

        int(

            data["execution_status"]
            .eq("Success")
            .sum()

        )

        if total else 0

    )

    unsuccessful = total - successful

    rate = (

        successful / total * 100

        if total else None

    )

    st.divider()

    show_kpis([

        (
            "Registered Agents",
            len(profiles),
            BLUE
        ),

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
            "Success Rate",

            format_pct(rate),

            GREEN if rate is not None
            and rate >= AGENT_SLO

            else AMBER
        )

    ])

    healthy_agents = int(

        profiles["health_status"]
        .eq("Healthy")
        .sum()

    )

    critical_agents = int(

        profiles["health_status"]
        .eq("Critical")
        .sum()

    )

    show_kpis([

        (
            "Healthy Agents",
            healthy_agents,
            GREEN
        ),

        (
            "Critical Agents",
            critical_agents,
            RED
        ),

        (
            "Unsuccessful Executions",
            unsuccessful,
            RED
        )

    ])

    st.divider()

    # ======================================
    # INVESTIGATION WORKSPACE
    # ======================================

    tab1, tab2, tab3 = st.tabs([

        "Performance",

        "Model & Token Usage",

        "Failure Investigation"

    ])

    with tab1:

        render_performance(

            profiles,

            data,

            hours

        )

    with tab2:

        render_usage(

            profiles,

            data,

            hours

        )

    with tab3:

        render_failures(data)

    st.divider()

    st.caption(

        "SENTINEL 2.0 | Agent Intelligence | "

        "All operational data is simulated."

    )
