
from database.performance_queries import get_service_performance


# ==========================================
# SERVICE LEVEL OBJECTIVES
# ==========================================

SERVICE_OBJECTIVES = {

    "AI Service": 99,

    "RPA": 98,

    "AI Agent": 97,

    "Low-code": 99,

    "Data Service": 98

}


# ==========================================
# SLO AND ERROR BUDGET ASSESSMENT
# ==========================================

def assess_slo(total, unsuccessful, target):

    if total < 0 or unsuccessful < 0 or unsuccessful > total:

        raise ValueError("Invalid execution counts.")

    if target is not None and not 0 < target < 100:

        raise ValueError("Invalid SLO target.")

    if target is None or total == 0:

        return {

            "slo_target": target,

            "slo_status": (
                "Not configured"
                if target is None
                else "No data"
            ),

            "allowed_failures": None,

            "remaining_error_budget": None,

            "error_budget_consumed_pct": None,

            "burn_rate": None

        }

    # Permitted error rate

    permitted_error_rate = (100 - target) / 100

    # Actual error rate

    actual_error_rate = unsuccessful / total

    # Theoretical error budget

    error_budget = total * permitted_error_rate

    # Maximum permitted whole failures

    allowed_failures = (
        total * (100 - target)
    ) // 100

    # Remaining failure allowance

    remaining_budget = allowed_failures - unsuccessful

    # Error budget burn rate

    burn_rate = actual_error_rate / permitted_error_rate

    # SLO assessment using exact counts

    slo_status = (
        "Met"
        if unsuccessful * 100 <= total * (100 - target)
        else "Breached"
    )

    return {

        "slo_target": target,

        "slo_status": slo_status,

        "allowed_failures": allowed_failures,

        "remaining_error_budget": remaining_budget,

        "error_budget_consumed_pct": round(
            unsuccessful / error_budget * 100,
            2
        ),

        "burn_rate": round(burn_rate, 2)

    }


# ==========================================
# SERVICE RELIABILITY REPORT
# ==========================================

def get_reliability_report(hours=168):

    if hours <= 0:

        raise ValueError("Hours must be positive.")

    services = get_service_performance(hours)

    results = []

    for service in services:

        target = SERVICE_OBJECTIVES.get(
            service["service_type"]
        )

        total = service["total_executions"]

        unsuccessful = service["unsuccessful_executions"]

        assessment = assess_slo(
            total,
            unsuccessful,
            target
        )

        results.append({

            **service,

            **assessment

        })

    return results


# ==========================================
# PORTFOLIO RELIABILITY SUMMARY
# ==========================================

def get_reliability_summary(hours=168):

    services = get_reliability_report(hours)

    total_executions = sum(

        s["total_executions"]

        for s in services

    )

    successful_executions = sum(

        s["successful_executions"]

        for s in services

    )

    success_rate = (

        successful_executions / total_executions * 100

        if total_executions > 0

        else None

    )

    return {

        "total_services": len(services),

        "total_executions": total_executions,

        "successful_executions": successful_executions,

        "portfolio_success_rate": (
            round(success_rate, 2)
            if success_rate is not None
            else None
        ),

        "slo_met": sum(

            s["slo_status"] == "Met"

            for s in services

        ),

        "slo_breached": sum(

            s["slo_status"] == "Breached"

            for s in services

        ),

        "no_data": sum(

            s["slo_status"] == "No data"

            for s in services

        ),

        "not_configured": sum(

            s["slo_status"] == "Not configured"

            for s in services

        )

    }


# ==========================================
# QUERY TESTING
# ==========================================

if __name__ == "__main__":

    print("\nSENTINEL RELIABILITY ENGINE")
    print("=" * 60)

    print("\nPORTFOLIO RELIABILITY SUMMARY")
    print("-" * 60)

    summary = get_reliability_summary()

    for key, value in summary.items():

        print(f"{key}: {value}")

    print("\nSERVICE LEVEL OBJECTIVE ASSESSMENT")
    print("-" * 60)

    for service in get_reliability_report():

        print("\nService:", service["service_name"])

        print("Executions:", service["total_executions"])

        print("Success rate:", service["success_rate"])

        print("SLO target:", service["slo_target"])

        print("SLO status:", service["slo_status"])

        print("Allowed failures:", service["allowed_failures"])

        print(
            "Remaining error budget:",
            service["remaining_error_budget"]
        )

        print("Burn rate:", service["burn_rate"])

        print("-" * 60)

    print("\nReliability assessment completed.")
