
from contextlib import closing

from database.connection import get_connection


# ==========================================
# SERVICE PERFORMANCE SUMMARY
# ==========================================

def get_service_performance(hours=168):

    period = f"-{hours} hours"

    with closing(get_connection()) as connection:

        records = connection.execute("""

            WITH execution_summary AS (

                SELECT

                    service_id,

                    COUNT(*) AS total_executions,

                    SUM(CASE
                        WHEN execution_status = 'Success'
                        THEN 1 ELSE 0
                    END) AS successful_executions,

                    SUM(CASE
                        WHEN execution_status IN (
                            'Failed', 'Timeout'
                        )
                        THEN 1 ELSE 0
                    END) AS unsuccessful_executions,

                    ROUND(AVG(duration_ms), 2)
                        AS average_duration_ms,

                    MAX(duration_ms)
                        AS maximum_duration_ms

                FROM execution_logs

                WHERE executed_at >= datetime('now', ?)
                  AND executed_at <= datetime('now')

                GROUP BY service_id

            )

            SELECT

                s.service_id,
                s.service_name,
                s.service_type,

                COALESCE(e.total_executions, 0)
                    AS total_executions,

                COALESCE(e.successful_executions, 0)
                    AS successful_executions,

                COALESCE(e.unsuccessful_executions, 0)
                    AS unsuccessful_executions,

                ROUND(
                    100.0 * e.successful_executions
                    / NULLIF(e.total_executions, 0),
                    2
                ) AS success_rate,

                ROUND(
                    100.0 * e.unsuccessful_executions
                    / NULLIF(e.total_executions, 0),
                    2
                ) AS failure_rate,

                e.average_duration_ms,

                e.maximum_duration_ms

            FROM services s

            LEFT JOIN execution_summary e
                ON s.service_id = e.service_id

            ORDER BY success_rate DESC, s.service_name

        """, (period,)).fetchall()

        return [dict(record) for record in records]


# ==========================================
# HISTORICAL HEALTH TREND
# ==========================================

def get_health_trend(hours=168):

    period = f"-{hours} hours"

    with closing(get_connection()) as connection:

        records = connection.execute("""

            SELECT

                strftime(
                    '%Y-%m-%d %H:00:00',
                    recorded_at
                ) AS hour,

                COUNT(*) AS total_checks,

                SUM(CASE
                    WHEN health_status = 'Healthy'
                    THEN 1 ELSE 0
                END) AS healthy_checks,

                SUM(CASE
                    WHEN health_status = 'Degraded'
                    THEN 1 ELSE 0
                END) AS degraded_checks,

                SUM(CASE
                    WHEN health_status = 'Critical'
                    THEN 1 ELSE 0
                END) AS critical_checks,

                ROUND(AVG(latency_ms), 2)
                    AS average_latency_ms,

                MAX(latency_ms)
                    AS maximum_latency_ms,

                ROUND(
                    100.0 * SUM(CASE
                        WHEN health_status = 'Healthy'
                        THEN 1 ELSE 0
                    END) / COUNT(*),
                    2
                ) AS healthy_check_rate

            FROM service_health

            WHERE recorded_at >= datetime('now', ?)
              AND recorded_at <= datetime('now')

            GROUP BY hour

            ORDER BY hour

        """, (period,)).fetchall()

        return [dict(record) for record in records]


# ==========================================
# HISTORICAL EXECUTION TREND
# ==========================================

def get_execution_trend(hours=168):

    period = f"-{hours} hours"

    with closing(get_connection()) as connection:

        records = connection.execute("""

            SELECT

                strftime(
                    '%Y-%m-%d %H:00:00',
                    executed_at
                ) AS hour,

                COUNT(*) AS total_executions,

                SUM(CASE
                    WHEN execution_status = 'Success'
                    THEN 1 ELSE 0
                END) AS successful_executions,

                SUM(CASE
                    WHEN execution_status = 'Failed'
                    THEN 1 ELSE 0
                END) AS failed_executions,

                SUM(CASE
                    WHEN execution_status = 'Timeout'
                    THEN 1 ELSE 0
                END) AS timed_out_executions,

                ROUND(
                    100.0 * SUM(CASE
                        WHEN execution_status = 'Success'
                        THEN 1 ELSE 0
                    END) / COUNT(*),
                    2
                ) AS success_rate

            FROM execution_logs

            WHERE executed_at >= datetime('now', ?)
              AND executed_at <= datetime('now')

            GROUP BY hour

            ORDER BY hour

        """, (period,)).fetchall()

        return [dict(record) for record in records]


# ==========================================
# QUERY TEST
# ==========================================

if __name__ == "__main__":

    print("\nSERVICE PERFORMANCE - LAST 7 DAYS")
    print("=" * 60)

    performance = get_service_performance()

    for service in performance:

        rate = service["success_rate"]

        rate_display = (
            f"{rate:.2f}%"
            if rate is not None
            else "N/A"
        )

        print(
            service["service_name"],
            f'Executions: {service["total_executions"]}',
            f'Success Rate: {rate_display}',
            sep=" | "
        )

    print("\nHEALTH TREND")
    print("=" * 60)

    health = get_health_trend()

    print("Hourly health records:", len(health))

    for row in health[-3:]:
        print(row)

    print("\nEXECUTION TREND")
    print("=" * 60)

    executions = get_execution_trend()

    print("Hourly execution records:", len(executions))

    for row in executions[-3:]:
        print(row)

    print("\nPerformance queries completed.")
