
from database.connection import get_connection
from contextlib import closing


# ==========================================
# LATEST SERVICE HEALTH - REUSABLE CTE
# ==========================================

LATEST_HEALTH_CTE = """

    WITH ranked_health AS (

        SELECT
            service_id,
            health_status,
            latency_ms,
            recorded_at,

            ROW_NUMBER() OVER (
                PARTITION BY service_id
                ORDER BY recorded_at DESC, health_id DESC
            ) AS row_num

        FROM service_health

    ),

    current_health AS (

        SELECT
            s.service_id,
            s.service_name,
            s.service_type,
            s.environment,
            s.owner,

            COALESCE(
                h.health_status, 'Unknown'
            ) AS health_status,

            h.latency_ms,
            h.recorded_at

        FROM services s

        LEFT JOIN ranked_health h

            ON s.service_id = h.service_id
            AND h.row_num = 1

    )

"""


# ==========================================
# RETRIEVE CURRENT SERVICE HEALTH
# ==========================================

def get_latest_service_health():

    with closing(get_connection()) as connection:

        records = connection.execute(

            LATEST_HEALTH_CTE + """

                SELECT *
                FROM current_health
                ORDER BY service_id

            """

        ).fetchall()

        return [dict(record) for record in records]


# ==========================================
# PORTFOLIO SUMMARY
# ==========================================

def get_portfolio_summary():

    with closing(get_connection()) as connection:

        record = connection.execute(

            LATEST_HEALTH_CTE + """

                SELECT

                    COUNT(*) AS total_services,

                    COUNT(CASE
                        WHEN health_status = 'Healthy'
                        THEN 1
                    END) AS healthy_services,

                    COUNT(CASE
                        WHEN health_status = 'Degraded'
                        THEN 1
                    END) AS degraded_services,

                    COUNT(CASE
                        WHEN health_status = 'Critical'
                        THEN 1
                    END) AS critical_services,

                    COUNT(CASE
                        WHEN health_status = 'Unknown'
                        THEN 1
                    END) AS unknown_services,

                    ROUND(
                        AVG(latency_ms), 2
                    ) AS average_latency_ms

                FROM current_health

            """

        ).fetchone()

        return dict(record)


# ==========================================
# ACTIVE INCIDENT COUNT
# ==========================================

def get_active_incident_count():

    with closing(get_connection()) as connection:

        record = connection.execute("""

            SELECT COUNT(*) AS active_incidents

            FROM incidents

            WHERE status IN ('Open', 'Investigating')

        """).fetchone()

        return record["active_incidents"]


# ==========================================
# QUERY TESTING
# ==========================================

if __name__ == "__main__":

    print("\nPORTFOLIO SUMMARY")
    print("-" * 50)

    summary = get_portfolio_summary()

    for key, value in summary.items():

        print(f"{key}: {value}")


    print("\nCURRENT SERVICE HEALTH")
    print("-" * 50)

    services = get_latest_service_health()

    for service in services:

        print(
            service["service_name"],
            service["health_status"],
            service["latency_ms"],
            sep=" | "
        )


    print("\nINCIDENT SUMMARY")
    print("-" * 50)

    print(
        f"Active incidents: {get_active_incident_count()}"
    )
