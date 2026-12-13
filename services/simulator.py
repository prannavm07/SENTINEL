
import random

from datetime import datetime, timezone
from database.repository import get_services


# ==========================================
# SERVICE PERFORMANCE PROFILES
# ==========================================

SERVICE_PROFILES = {

    "AI Service": {
        "min_latency": 100,
        "max_latency": 600,
        "warning_threshold": 1000,
        "critical_threshold": 3000,
        "failure_probability": 0.03
    },

    "RPA": {
        "min_latency": 100,
        "max_latency": 500,
        "warning_threshold": 800,
        "critical_threshold": 2500,
        "failure_probability": 0.05
    },

    "AI Agent": {
        "min_latency": 400,
        "max_latency": 1500,
        "warning_threshold": 1800,
        "critical_threshold": 4000,
        "failure_probability": 0.08
    },

    "Low-code": {
        "min_latency": 100,
        "max_latency": 700,
        "warning_threshold": 1000,
        "critical_threshold": 3000,
        "failure_probability": 0.04
    },

    "Data Service": {
        "min_latency": 200,
        "max_latency": 1000,
        "warning_threshold": 1500,
        "critical_threshold": 4000,
        "failure_probability": 0.06
    }

}


# ==========================================
# HEALTH CLASSIFICATION
# ==========================================

def classify_health(latency, execution_status, profile):

    if execution_status in ("Failed", "Timeout"):

        return "Critical"

    if latency >= profile["critical_threshold"]:

        return "Critical"

    elif latency >= profile["warning_threshold"]:

        return "Degraded"

    else:

        return "Healthy"


# ==========================================
# SIMULATE INDIVIDUAL SERVICE
# ==========================================

def simulate_service(service):

    service_type = service["service_type"]

    profile = SERVICE_PROFILES.get(service_type)

    if profile is None:

        raise ValueError(
            f"Unsupported service type: {service_type}"
        )

    latency = random.randint(
        profile["min_latency"],
        profile["max_latency"]
    )

    execution_status = "Success"

    error_message = None

    # --------------------------------------
    # SIMULATE PERFORMANCE DEGRADATION
    # --------------------------------------

    if random.random() < 0.15:

        latency = random.randint(
            profile["warning_threshold"],
            profile["critical_threshold"] + 1000
        )

    # --------------------------------------
    # SIMULATE EXECUTION FAILURE
    # --------------------------------------

    if random.random() < profile["failure_probability"]:

        execution_status = random.choice([
            "Failed",
            "Timeout"
        ])

        if execution_status == "Timeout":

            error_message = "Request timeout exceeded"

            latency = max(
                latency,
                profile["critical_threshold"]
            )

        else:

            error_message = random.choice([
                "Authentication failure",
                "API connection error",
                "Service unavailable",
                "Unexpected execution error"
            ])

    # --------------------------------------
    # CLASSIFY SERVICE HEALTH
    # --------------------------------------

    health_status = classify_health(
        latency,
        execution_status,
        profile
    )

    # --------------------------------------
    # GENERATE TELEMETRY RECORD
    # --------------------------------------

    telemetry = {

        "service_id": service["service_id"],

        "service_name": service["service_name"],

        "service_type": service_type,

        "health_status": health_status,

        "latency_ms": latency,

        "execution_status": execution_status,

        "error_message": error_message,

        "recorded_at": datetime.now(
            timezone.utc
        ).strftime("%Y-%m-%d %H:%M:%S")

    }

    return telemetry


# ==========================================
# SIMULATE ENTIRE SERVICE PORTFOLIO
# ==========================================

def simulate_portfolio():

    services = get_services()

    results = []

    for service in services:

        telemetry = simulate_service(service)

        results.append(telemetry)

    return results


# ==========================================
# ENGINE TEST
# ==========================================

if __name__ == "__main__":

    print("\nSENTINEL TELEMETRY ENGINE")
    print("=" * 60)

    results = simulate_portfolio()

    for result in results:

        print("\nService:", result["service_name"])

        print("Type:", result["service_type"])

        print("Health:", result["health_status"])

        print("Latency:", result["latency_ms"], "ms")

        print("Execution:", result["execution_status"])

        print("Error:", result["error_message"])

        print("Timestamp:", result["recorded_at"])

        print("-" * 60)

    print(f"\nServices monitored: {len(results)}")

    print("Telemetry simulation completed.")
