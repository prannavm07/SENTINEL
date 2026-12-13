
import streamlit as st
from html import escape


# ==========================================
# CUSTOM KPI CARD
# ==========================================

def metric_card(label, value, color="#38BDF8"):

    safe_label = escape(str(label))
    safe_value = escape(str(value))

    allowed_colors = {
        "#38BDF8",
        "#4ADE80",
        "#FBBF24",
        "#F87171"
    }

    if color not in allowed_colors:
        color = "#38BDF8"

    st.html(
        f"""
        <div class="sentinel-card">
            <div class="sentinel-label">
                {safe_label}
            </div>
            <div class="sentinel-value"
                 style="color: {color};">
                {safe_value}
            </div>
        </div>
        """
    )


# ==========================================
# CUSTOM SERVICE STATUS
# ==========================================

def service_status(name, status):

    status_classes = {
        "Healthy": "healthy",
        "Degraded": "degraded",
        "Critical": "critical"
    }

    css_class = status_classes.get(status, "unknown")

    safe_name = escape(str(name))
    safe_status = escape(str(status))

    st.html(
        f"""
        <div class="service-row">
            <span class="service-name">
                {safe_name}
            </span>
            <span class="status-indicator {css_class}">
                <span class="status-dot"></span>
                {safe_status}
            </span>
        </div>
        """
    )
