
import streamlit as st

from pathlib import Path

from modules import (
    overview,
    portfolio_health,
    agent_health,
    account_health,
    incident_management,
    telemetry_explorer,
    governance_workspace
)


# ==========================================
# APPLICATION CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="SENTINEL | Control Centre",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ==========================================
# LOAD STYLESHEETS
# ==========================================

ROOT = Path(__file__).resolve().parent

stylesheets = [
    ROOT / "assets" / "style.css",
    ROOT / "assets" / "final_style.css"
]

for stylesheet in stylesheets:

    if stylesheet.exists():

        css = stylesheet.read_text(
            encoding="utf-8"
        )

        st.html(f"<style>{css}</style>")


# ==========================================
# PAGE REGISTRY
# ==========================================

pages = {
    "Overview":
        overview.render,

    "Portfolio Health":
        portfolio_health.render,

    "Agent Health":
        agent_health.render,

    "Account Health":
        account_health.render,

    "Incident Management":
        incident_management.render,

    "Telemetry Explorer":
        telemetry_explorer.render,

    "Model Registry":
        governance_workspace.render_model_registry,

    "Operational Readiness":
        governance_workspace.render_operational_readiness,

    "Audit & Governance":
        governance_workspace.render_audit_governance
}


# ==========================================
# SIDEBAR NAVIGATION
# ==========================================

with st.sidebar:

    st.html("""
<div class="sentinel-brand">

    <div class="sentinel-brand-title">
        🛡️ SENTINEL
    </div>

    <div class="sentinel-brand-subtitle">
        AI &amp; AUTOMATION CONTROL CENTRE
    </div>

</div>
""")

    st.divider()

    st.caption("OPERATIONS WORKSPACE")

    page = st.radio(
        "Navigation",
        list(pages.keys()),
        label_visibility="collapsed",
        key="sentinel_navigation"
    )

    st.divider()

    st.html("""
<div class="sentinel-environment">

    <div class="sentinel-environment-title">
        DEVELOPMENT ENVIRONMENT
    </div>

    <div class="sentinel-environment-text">

        Version 2.0.0<br>
        Local SQLite Database<br>
        Synthetic Operational Data<br>
        Independent Monitoring Worker

    </div>

</div>
""")

    st.caption(
        "AI & Automation Operations Portfolio Project"
    )


# ==========================================
# PAGE ROUTING
# ==========================================

pages[page]()
