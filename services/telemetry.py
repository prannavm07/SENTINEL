from contextlib import closing

from database.connection import get_connection
from services.simulator import simulate_portfolio
from database.incident_queries import process_incident


def store_telemetry(records, detect_incidents=False):

    with closing(get_connection()) as c:
        with c:

            c.execute("BEGIN IMMEDIATE")

            for record in records:

                c.execute("""
                    INSERT INTO service_health (
                        service_id,
                        health_status,
                        latency_ms,
                        recorded_at
                    )
                    VALUES (?, ?, ?, ?)
                """, (
                    record["service_id"],
                    record["health_status"],
                    record["latency_ms"],
                    record["recorded_at"]
                ))

                c.execute("""
                    INSERT INTO execution_logs (
                        service_id,
                        execution_status,
                        duration_ms,
                        error_message,
                        executed_at
                    )
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    record["service_id"],
                    record["execution_status"],
                    record["latency_ms"],
                    record["error_message"],
                    record["recorded_at"]
                ))

                if detect_incidents:
                    process_incident(c, record)

    return len(records)


def run_monitoring_cycle():

    records = simulate_portfolio()

    if not records:
        print("No registered services found.")
        return []

    count = store_telemetry(
        records,
        detect_incidents=True
    )

    print(
        f"Monitoring cycle completed: "
        f"{count} services processed."
    )

    return records


def get_telemetry_counts():

    with closing(get_connection()) as c:

        health_count = c.execute(
            "SELECT COUNT(*) FROM service_health"
        ).fetchone()[0]

        execution_count = c.execute(
            "SELECT COUNT(*) FROM execution_logs"
        ).fetchone()[0]

    return {
        "health_records": health_count,
        "execution_records": execution_count
    }


if __name__ == "__main__":

    run_monitoring_cycle()

    print(get_telemetry_counts())