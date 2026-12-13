
from database.connection import get_connection


# ==========================================
# CREATE DATABASE TABLES
# ==========================================

def create_tables():

    connection = get_connection()

    try:

        connection.executescript("""

            -- SERVICE REGISTRY

            CREATE TABLE IF NOT EXISTS services (

                service_id INTEGER PRIMARY KEY AUTOINCREMENT,

                service_name TEXT NOT NULL UNIQUE,

                service_type TEXT NOT NULL,

                environment TEXT NOT NULL DEFAULT 'Development',

                owner TEXT,

                created_at TEXT DEFAULT CURRENT_TIMESTAMP

            );


            -- SERVICE HEALTH HISTORY

            CREATE TABLE IF NOT EXISTS service_health (

                health_id INTEGER PRIMARY KEY AUTOINCREMENT,

                service_id INTEGER NOT NULL,

                health_status TEXT NOT NULL
                    CHECK (health_status IN (
                        'Healthy',
                        'Degraded',
                        'Critical',
                        'Unknown'
                    )),

                latency_ms REAL CHECK (latency_ms >= 0),

                recorded_at TEXT DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (service_id)
                    REFERENCES services(service_id)

            );


            -- EXECUTION LOGS

            CREATE TABLE IF NOT EXISTS execution_logs (

                execution_id INTEGER PRIMARY KEY AUTOINCREMENT,

                service_id INTEGER NOT NULL,

                execution_status TEXT NOT NULL
                    CHECK (execution_status IN (
                        'Success',
                        'Failed',
                        'Timeout'
                    )),

                duration_ms REAL CHECK (duration_ms >= 0),

                error_message TEXT,

                executed_at TEXT DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (service_id)
                    REFERENCES services(service_id)

            );


            -- INCIDENT MANAGEMENT

            CREATE TABLE IF NOT EXISTS incidents (

                incident_id INTEGER PRIMARY KEY AUTOINCREMENT,

                service_id INTEGER NOT NULL,

                severity TEXT NOT NULL
                    CHECK (severity IN (
                        'Low',
                        'Medium',
                        'High',
                        'Critical'
                    )),

                status TEXT NOT NULL DEFAULT 'Open'
                    CHECK (status IN (
                        'Open',
                        'Investigating',
                        'Resolved'
                    )),

                description TEXT NOT NULL,

                created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                resolved_at TEXT,

                FOREIGN KEY (service_id)
                    REFERENCES services(service_id)

            );

        """)

        connection.commit()

        print("Database tables created successfully.")

    except Exception as error:

        connection.rollback()

        print(f"Database error: {error}")

        raise

    finally:

        connection.close()


# ==========================================
# RUN SCHEMA INITIALISATION
# ==========================================

if __name__ == "__main__":

    create_tables()
