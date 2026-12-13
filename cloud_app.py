
import sys
import runpy
import subprocess
import streamlit as st

from pathlib import Path

ROOT = Path(__file__).resolve().parent


@st.cache_resource
def initialise_demo():

    modules = [
        "database.schema",
        "database.seed",
        "database.portfolio_queries",
        "database.identity_queries",
        "database.incident_queries",
        "database.governance_queries",
        "services.historical"
    ]

    for module in modules:

        subprocess.run(
            [sys.executable, "-m", module],
            cwd=ROOT,
            check=True
        )

    from services.telemetry import run_monitoring_cycle

    run_monitoring_cycle()

    return True


def generate_telemetry():

    from services.telemetry import run_monitoring_cycle

    run_monitoring_cycle()


initialise_demo()

# Load the existing SENTINEL application

runpy.run_path(
    str(ROOT / "app.py"),
    run_name="__main__"
)


# Cloud demonstration controls

with st.sidebar:

    st.divider()

    st.caption("CLOUD DEMONSTRATION")

    st.info(
        "Online demo using synthetic data. "
        "Monitoring cycles can be triggered manually."
    )

    st.button(
        "Generate Live Telemetry",
        on_click=generate_telemetry,
        width="stretch"
    )

    st.caption(
        "The independent monitoring worker "
        "is available in the local installation."
    )
