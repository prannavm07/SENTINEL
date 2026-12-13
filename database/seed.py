
from database.connection import get_connection


# ==========================================
# SYNTHETIC SERVICE PORTFOLIO
# ==========================================

SERVICES = [

    (
        "Microsoft 365 Copilot",
        "AI Service",
        "Development",
        "AI Operations",
        "Healthy",
        240
    ),

    (
        "Billing Automation",
        "RPA",
        "Development",
        "Automation Operations",
        "Healthy",
        180
    ),

    (
        "Customer Knowledge Agent",
        "AI Agent",
        "Development",
        "AI Operations",
        "Degraded",
        1850
    ),

    (
        "Power Automate",
        "Low-code",
        "Development",
        "Automation Operations",
        "Healthy",
        320
    ),

    (
        "Document Processing Agent",
        "AI Agent",
        "Development",
        "AI Operations",
        "Critical",
        5200
    ),

    (
        "Data Refresh Pipeline",
        "Data Service",
        "Development",
        "Data Operations",
        "Degraded",
        2400
    )

]


# ==========================================
# SEED DATABASE
# ==========================================

def seed_database():

    connection = get_connection()

    try:

        for service in SERVICES:

            name, service_type, environment, owner, status, latency = service

            # INSERT SERVICE RECORD

            connection.execute("""

                INSERT INTO services (
                    service_name,
                    service_type,
                    environment,
                    owner
                )

                VALUES (?, ?, ?, ?)

                ON CONFLICT(service_name) DO NOTHING

            """, (name, service_type, environment, owner))


            # RETRIEVE SERVICE ID

            service_record = connection.execute("""

                SELECT service_id
                FROM services
                WHERE service_name = ?

            """, (name,)).fetchone()

            service_id = service_record["service_id"]


            # INSERT INITIAL HEALTH RECORD

            connection.execute("""

                INSERT INTO service_health (
                    service_id,
                    health_status,
                    latency_ms
                )

                SELECT ?, ?, ?

                WHERE NOT EXISTS (

                    SELECT 1
                    FROM service_health
                    WHERE service_id = ?

                )

            """, (service_id, status, latency, service_id))


            print(f"Service initialised: {name}")


        connection.commit()

        print("\nDatabase seeded successfully.")


    except Exception as error:

        connection.rollback()

        print(f"Seeding error: {error}")

        raise

    finally:

        connection.close()


# ==========================================
# EXECUTE DATABASE SEEDING
# ==========================================

if __name__ == "__main__":

    seed_database()
