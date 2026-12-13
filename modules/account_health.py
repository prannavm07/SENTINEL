
import streamlit as st
import pandas as pd
import plotly.express as px

from components.ui import metric_card, service_status

from database.identity_queries import (

    get_account_data,

    get_account_events,

    perform_account_action

)


# ==========================================
# DESIGN CONSTANTS
# ==========================================

BLUE = "#38BDF8"
GREEN = "#4ADE80"
AMBER = "#FBBF24"
RED = "#F87171"

COLORS = {

    "Healthy": GREEN,

    "Warning": AMBER,

    "Critical": RED,

    "Unknown": "#94A3B8"

}


# ==========================================
# REUSABLE KPI FUNCTION
# ==========================================

def show_kpis(items):

    columns = st.columns(len(items))

    for column, item in zip(columns, items):

        with column:

            metric_card(*item)


# ==========================================
# TAB 1 - ACCOUNT REGISTRY
# ==========================================

def render_registry(df):

    st.subheader("Service Account Registry")

    status = st.selectbox(

        "Account Health Filter",

        [

            "All",

            "Healthy",

            "Warning",

            "Critical",

            "Unknown"

        ]

    )

    filtered = df.copy()

    if status != "All":

        filtered = filtered[

            filtered["account_health"] == status

        ]

    if filtered.empty:

        st.info("No matching accounts.")

        return

    for _, account in filtered.iterrows():

        display_status = account["account_health"]

        if display_status == "Warning":

            display_status = "Degraded"

        service_status(

            account["account_name"],

            display_status

        )

    st.divider()

    display = filtered[[

        "account_name",

        "service_name",

        "account_type",

        "permission_scope",

        "account_health",

        "days_to_expiry",

        "auth_failures_24h",

        "owner"

    ]].rename(columns={

        "account_name": "Account",

        "service_name": "Associated Service",

        "account_type": "Identity Type",

        "permission_scope": "Permission Scope",

        "account_health": "Account Health",

        "days_to_expiry": "Days to Expiry",

        "auth_failures_24h": "Auth Failures (24H)",

        "owner": "Owner"

    })

    st.dataframe(display, hide_index=True)


# ==========================================
# TAB 2 - CREDENTIAL MONITORING
# ==========================================

def render_credentials(df):

    st.subheader("Credential Expiry Monitor")

    expired = df[df["days_to_expiry"] <= 0]

    expiring = df[

        (df["days_to_expiry"] > 0)

        & (df["days_to_expiry"] <= 30)

    ]

    show_kpis([

        ("Expired / Due Today", len(expired), RED),

        ("Expiring in 30 Days", len(expiring), AMBER),

        (
            "Beyond 30 Days",
            int((df["days_to_expiry"] > 30).sum()),
            GREEN
        )

    ])

    if not expired.empty:

        st.error(

            f"{len(expired)} account credential(s) "

            "are expired or due today."

        )

    if not expiring.empty:

        st.warning(

            f"{len(expiring)} account credential(s) "

            "require upcoming rotation."

        )

    chart_data = df.sort_values(

        "days_to_expiry",

        ascending=False

    ).copy()

    chart_data["expiry_status"] = "Valid"

    chart_data.loc[

        chart_data["days_to_expiry"] <= 30,

        "expiry_status"

    ] = "Expiring"

    chart_data.loc[

        chart_data["days_to_expiry"] <= 0,

        "expiry_status"

    ] = "Expired / Due"

    fig = px.bar(

        chart_data,

        x="days_to_expiry",

        y="account_name",

        orientation="h",

        color="expiry_status",

        color_discrete_map={

            "Valid": GREEN,

            "Expiring": AMBER,

            "Expired / Due": RED

        },

        labels={

            "days_to_expiry": "Days Until Expiry",

            "account_name": "Account",

            "expiry_status": "Credential Status"

        }

    )

    fig.add_vline(

        x=30,

        line_dash="dash",

        line_color=AMBER,

        annotation_text="Rotation Warning"

    )

    fig.add_vline(

        x=0,

        line_color=RED

    )

    fig.update_layout(

        template="plotly_dark",

        paper_bgcolor="#0B1120",

        plot_bgcolor="#151F30",

        height=380

    )

    fig.update_yaxes(automargin=True)

    st.plotly_chart(

        fig,

        theme=None,

        width="stretch",

        key="credential_expiry_chart"

    )

    st.subheader("Credential Details")

    st.dataframe(

        df.sort_values("days_to_expiry")[[

            "account_name",

            "credential_expiry",

            "last_rotated",

            "days_to_expiry"

        ]],

        hide_index=True

    )


# ==========================================
# TAB 3 - AUTHENTICATION & ACCESS
# ==========================================

def render_access(df):

    st.subheader("Authentication Monitoring")

    failures = int(df["auth_failures_24h"].sum())

    affected = int(

        (df["auth_failures_24h"] > 0).sum()

    )

    reviews_due = int(

        (df["days_to_review"] <= 0).sum()

    )

    show_kpis([

        ("Auth Failures (24H)", failures, RED),

        ("Affected Accounts", affected, AMBER),

        ("Access Reviews Due", reviews_due, AMBER)

    ])

    st.caption(

        "Authentication errors are inferred from associated "
        "service execution logs. This is not an identity "
        "provider sign-in log."

    )

    st.divider()

    st.subheader("Authentication Errors by Account")

    errors = df[

        df["auth_failures_24h"] > 0

    ].sort_values("auth_failures_24h")

    if errors.empty:

        st.info(

            "No authentication errors recorded "
            "in the past 24 hours."

        )

    else:

        fig = px.bar(

            errors,

            x="auth_failures_24h",

            y="account_name",

            orientation="h",

            color_discrete_sequence=[RED],

            labels={

                "auth_failures_24h": "Authentication Errors",

                "account_name": "Service Account"

            }

        )

        fig.update_layout(

            template="plotly_dark",

            paper_bgcolor="#0B1120",

            plot_bgcolor="#151F30",

            height=350

        )

        st.plotly_chart(

            fig,

            theme=None,

            width="stretch",

            key="authentication_errors"

        )

    st.divider()

    st.subheader("Permission Review Register")

    review = df[[

        "account_name",

        "permission_scope",

        "review_due",

        "days_to_review",

        "owner"

    ]].copy()

    review["Review Status"] = review[

        "days_to_review"

    ].apply(

        lambda days: "Due / Overdue"

        if days <= 0 else "Scheduled"

    )

    st.dataframe(

        review.sort_values("days_to_review"),

        hide_index=True

    )


# ==========================================
# TAB 4 - ACCOUNT LIFECYCLE MANAGEMENT
# ==========================================

def render_lifecycle(df):

    st.subheader("Account Lifecycle Management")

    st.warning(

        "Simulation mode. These actions modify only "

        "local demonstration metadata. They do not "

        "rotate real credentials or change permissions."

    )

    selected = st.selectbox(

        "Select Service Account",

        df["account_name"].tolist(),

        key="lifecycle_account"

    )

    account = df[

        df["account_name"] == selected

    ].iloc[0]

    st.write(

        "Associated service:",

        account["service_name"]

    )

    st.write(

        "Permission scope:",

        account["permission_scope"]

    )

    show_kpis([

        (
            "Days to Expiry",

            account["days_to_expiry"],

            RED if account["days_to_expiry"] <= 0

            else AMBER

        ),

        (
            "Days to Review",

            account["days_to_review"],

            RED if account["days_to_review"] <= 0

            else BLUE

        )

    ])

    st.divider()

    action = st.radio(

        "Lifecycle Action",

        [

            "Rotate credential",

            "Review permissions"

        ]

    )

    if action == "Rotate credential":

        st.caption(

            "Sets the simulated credential expiry "

            "to 90 days from today and records the "

            "rotation event."

        )

    else:

        st.caption(

            "Records a simulated access review "

            "and schedules the next review in 90 days."

        )

    confirmed = st.checkbox(

        "I confirm this is a simulation.",

        key=f"account_confirm_{selected}_{action}"

    )

    if st.button(

        "Execute Simulated Action",

        disabled=not confirmed,

        type="primary"

    ):

        try:

            perform_account_action(

                int(account["service_id"]),

                action

            )

            st.session_state["identity_action_message"] = (

                f"Simulated action completed: "

                f"{action} — {selected}"

            )

            st.rerun()

        except Exception as error:

            st.error(f"Action failed: {error}")

    st.divider()

    st.subheader("Account Lifecycle Audit History")

    events = get_account_events()

    if events:

        audit = pd.DataFrame(events)

        st.dataframe(

            audit.rename(columns={

                "event_at": "Timestamp (UTC)",

                "account_name": "Account",

                "action": "Action",

                "old_value": "Previous Date",

                "new_value": "Updated Date"

            }),

            hide_index=True

        )

        st.download_button(

            "Export Recent Account Audit History",

            audit.to_csv(index=False),

            file_name="account_audit.csv",

            mime="text/csv"

        )

    else:

        st.info("No account lifecycle events recorded.")


# ==========================================
# MAIN ACCOUNT HEALTH PAGE
# ==========================================

def render():

    st.title("Account Health")

    st.caption(

        "Identity monitoring, credential lifecycle "

        "and access governance."

    )

    st.caption(

        "Development Environment | Synthetic Identities"

    )

    message = st.session_state.pop(

        "identity_action_message",

        None

    )

    if message:

        st.success(message)

    st.button("Refresh Account Metrics")

    accounts = get_account_data()

    if not accounts:

        st.info("No registered service accounts.")

        return

    df = pd.DataFrame(accounts)

    st.divider()

    show_kpis([

        ("Service Accounts", len(df), BLUE),

        (
            "Healthy",
            int(df["account_health"].eq("Healthy").sum()),
            GREEN
        ),

        (
            "Warning",
            int(df["account_health"].eq("Warning").sum()),
            AMBER
        ),

        (
            "Critical",
            int(df["account_health"].eq("Critical").sum()),
            RED
        )

    ])

    show_kpis([

        (
            "Expired / Due Today",
            int((df["days_to_expiry"] <= 0).sum()),
            RED
        ),

        (
            "Auth Failures (24H)",
            int(df["auth_failures_24h"].sum()),
            AMBER
        ),

        (
            "Unknown Accounts",
            int(df["account_health"].eq("Unknown").sum()),
            AMBER
        )

    ])

    st.divider()

    tab1, tab2, tab3, tab4 = st.tabs([

        "Account Registry",

        "Credentials",

        "Authentication & Access",

        "Lifecycle Management"

    ])

    with tab1:

        render_registry(df)

    with tab2:

        render_credentials(df)

    with tab3:

        render_access(df)

    with tab4:

        render_lifecycle(df)
