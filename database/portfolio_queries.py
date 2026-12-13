
import pandas as pd

from datetime import datetime, timedelta, timezone
from contextlib import closing

from database.connection import get_connection
from database.queries import LATEST_HEALTH_CTE


# ==========================================
# SIMULATED SERVICE DEPENDENCIES
# ==========================================

DEPENDENCIES = [

    ("Billing Automation",
     "Data Refresh Pipeline"),

    ("Customer Knowledge Agent",
     "Data Refresh Pipeline"),

    ("Document Processing Agent",
     "Power Automate"),

    ("Power Automate",
     "Data Refresh Pipeline")

]


# ==========================================
# INITIALISE DEPENDENCY REGISTRY
# ==========================================

def initialise_dependencies():

    with closing(get_connection()) as connection:

        with connection:

            connection.execute("BEGIN")

            connection.execute("""

                CREATE TABLE IF NOT EXISTS
                service_dependencies (

                    dependency_id INTEGER
                        PRIMARY KEY AUTOINCREMENT,

                    dependent_service_id INTEGER
                        NOT NULL,

                    upstream_service_id INTEGER
                        NOT NULL,

                    UNIQUE (
                        dependent_service_id,
                        upstream_service_id
                    ),

                    CHECK (
                        dependent_service_id
                        != upstream_service_id
                    ),

                    FOREIGN KEY (dependent_service_id)
                        REFERENCES services(service_id),

                    FOREIGN KEY (upstream_service_id)
                        REFERENCES services(service_id)

                )

            """)

            for dependent, upstream in DEPENDENCIES:

                connection.execute("""

                    INSERT INTO service_dependencies (
                        dependent_service_id,
                        upstream_service_id
                    )

                    SELECT
                        d.service_id,
                        u.service_id

                    FROM services d

                    CROSS JOIN services u

                    WHERE d.service_name = ?
                      AND u.service_name = ?

                    ON CONFLICT (
                        dependent_service_id,
                        upstream_service_id
                    ) DO NOTHING

                """, (dependent, upstream))

            count = connection.execute(

                "SELECT COUNT(*) FROM service_dependencies"

            ).fetchone()[0]

    print(f"Registered dependencies: {count}")


# ==========================================
# RETRIEVE CONSISTENT PORTFOLIO SNAPSHOT
# ==========================================

def get_portfolio_snapshot(hours=168):

    if hours <= 0:
        raise ValueError("Hours must be positive.")

    end_time = datetime.now(timezone.utc)

    start_time = end_time - timedelta(hours=hours)

    start = start_time.strftime("%Y-%m-%d %H:%M:%S")

    end = end_time.strftime("%Y-%m-%d %H:%M:%S")

    with closing(get_connection()) as connection:

        # Establish a consistent read transaction

        connection.execute("BEGIN")

        # Current service registry

        registry = pd.read_sql_query(

            LATEST_HEALTH_CTE + """

                SELECT *
                FROM current_health
                ORDER BY service_name

            """,

            connection

        )

        # Historical health measurements

        health = pd.read_sql_query("""

            SELECT
                h.health_id,
                h.service_id,
                s.service_name,
                s.service_type,
                h.health_status,
                h.latency_ms,
                h.recorded_at

            FROM service_health h

            INNER JOIN services s
                ON h.service_id = s.service_id

            WHERE h.recorded_at >= ?
              AND h.recorded_at <= ?

            ORDER BY h.recorded_at, h.health_id

        """, connection, params=(start, end))

        # Historical execution logs

        executions = pd.read_sql_query("""

            SELECT
                e.execution_id,
                e.service_id,
                s.service_name,
                s.service_type,
                e.execution_status,
                e.duration_ms,
                e.error_message,
                e.executed_at

            FROM execution_logs e

            INNER JOIN services s
                ON e.service_id = s.service_id

            WHERE e.executed_at >= ?
              AND e.executed_at <= ?

            ORDER BY e.executed_at, e.execution_id

        """, connection, params=(start, end))

        # Registered service dependencies

        dependencies = pd.read_sql_query("""

            SELECT

                d.dependent_service_id,
                d.upstream_service_id,

                s1.service_name AS dependent_service,

                s2.service_name AS upstream_service

            FROM service_dependencies d

            INNER JOIN services s1
                ON d.dependent_service_id = s1.service_id

            INNER JOIN services s2
                ON d.upstream_service_id = s2.service_id

        """, connection)

    # Convert database timestamps

    health["recorded_at"] = pd.to_datetime(
        health["recorded_at"],
        utc=True
    )

    executions["executed_at"] = pd.to_datetime(
        executions["executed_at"],
        utc=True
    )

    health["latency_ms"] = pd.to_numeric(
        health["latency_ms"],
        errors="coerce"
    )

    executions["duration_ms"] = pd.to_numeric(
        executions["duration_ms"],
        errors="coerce"
    )

    return {

        "registry": registry,

        "health": health,

        "executions": executions,

        "dependencies": dependencies,

        "start_time": start_time,

        "end_time": end_time

    }


# ==========================================
# INITIALISATION AND TESTING
# ==========================================

if __name__ == "__main__":

    initialise_dependencies()

    snapshot = get_portfolio_snapshot(168)

    print("Registered services:",
          len(snapshot["registry"]))

    print("Historical health checks:",
          len(snapshot["health"]))

    print("Historical executions:",
          len(snapshot["executions"]))

    print("Registered dependencies:",
          len(snapshot["dependencies"]))

    print("Portfolio snapshot retrieved successfully.")
