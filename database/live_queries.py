
from contextlib import closing
from database.connection import get_connection


# ==========================================
# STORE WORKER HEARTBEAT
# ==========================================

def write_heartbeat(status, interval):

    with closing(get_connection()) as connection:

        with connection:

            connection.execute("""

                CREATE TABLE IF NOT EXISTS worker_status (

                    worker_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    interval_seconds INTEGER NOT NULL,
                    updated_at TEXT NOT NULL

                )

            """)

            connection.execute("""

                INSERT INTO worker_status (
                    worker_id,
                    status,
                    interval_seconds,
                    updated_at
                )

                VALUES (
                    'monitoring_worker',
                    ?,
                    ?,
                    CURRENT_TIMESTAMP
                )

                ON CONFLICT(worker_id) DO UPDATE SET

                    status = excluded.status,
                    interval_seconds = excluded.interval_seconds,
                    updated_at = excluded.updated_at

            """, (status, interval))


# ==========================================
# RETRIEVE WORKER HEARTBEAT
# ==========================================

def get_worker_heartbeat():

    with closing(get_connection()) as connection:

        table = connection.execute("""

            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name = 'worker_status'

        """).fetchone()

        if table is None:
            return None

        record = connection.execute("""

            SELECT *
            FROM worker_status
            WHERE worker_id = 'monitoring_worker'

        """).fetchone()

        return dict(record) if record else None


# ==========================================
# EXECUTION SUMMARY - LAST 24 HOURS
# ==========================================

def get_execution_summary():

    with closing(get_connection()) as connection:

        record = connection.execute("""

            SELECT

                COUNT(*) AS total_executions,

                COUNT(CASE
                    WHEN execution_status = 'Success'
                    THEN 1
                END) AS successful_executions,

                COUNT(CASE
                    WHEN execution_status IN (
                        'Failed', 'Timeout'
                    )
                    THEN 1
                END) AS unsuccessful_executions,

                ROUND(AVG(duration_ms), 2)
                    AS average_duration_ms

            FROM execution_logs

            WHERE executed_at >= datetime('now', '-24 hours')
              AND executed_at <= datetime('now')

        """).fetchone()

        summary = dict(record)

        total = summary["total_executions"]

        summary["success_rate"] = (
            summary["successful_executions"] / total * 100
            if total > 0
            else None
        )

        return summary


# ==========================================
# LATEST TELEMETRY TIMESTAMP
# ==========================================

def get_latest_telemetry():

    with closing(get_connection()) as connection:

        record = connection.execute("""

            SELECT MAX(executed_at) AS last_execution
            FROM execution_logs

        """).fetchone()

        return record["last_execution"]


# ==========================================
# RECENT EXECUTION ACTIVITY
# ==========================================

def get_recent_executions(limit=10):

    with closing(get_connection()) as connection:

        records = connection.execute("""

            SELECT

                e.executed_at,
                s.service_name,
                s.service_type,
                e.execution_status,
                e.duration_ms,
                e.error_message

            FROM execution_logs e

            INNER JOIN services s
                ON e.service_id = s.service_id

            ORDER BY
                e.executed_at DESC,
                e.execution_id DESC

            LIMIT ?

        """, (limit,)).fetchall()

        return [dict(record) for record in records]
