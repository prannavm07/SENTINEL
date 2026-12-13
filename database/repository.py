
from database.connection import get_connection
from contextlib import closing


# ==========================================
# CREATE - REGISTER A SERVICE
# ==========================================

def create_service(name, service_type, owner,
                   environment="Development"):

    with closing(get_connection()) as connection:

        with connection:

            cursor = connection.execute("""

                INSERT INTO services (
                    service_name,
                    service_type,
                    environment,
                    owner
                )

                VALUES (?, ?, ?, ?)

            """, (name, service_type, environment, owner))

            return cursor.lastrowid


# ==========================================
# READ - RETRIEVE ALL SERVICES
# ==========================================

def get_services():

    with closing(get_connection()) as connection:

        records = connection.execute("""

            SELECT
                service_id,
                service_name,
                service_type,
                environment,
                owner,
                created_at

            FROM services

            ORDER BY service_id

        """).fetchall()

        return [dict(record) for record in records]


# ==========================================
# READ - RETRIEVE INDIVIDUAL SERVICE
# ==========================================

def get_service(service_id):

    with closing(get_connection()) as connection:

        record = connection.execute("""

            SELECT *
            FROM services
            WHERE service_id = ?

        """, (service_id,)).fetchone()

        return dict(record) if record else None


# ==========================================
# UPDATE - CHANGE SERVICE OWNER
# ==========================================

def update_service_owner(service_id, new_owner):

    with closing(get_connection()) as connection:

        with connection:

            cursor = connection.execute("""

                UPDATE services

                SET owner = ?

                WHERE service_id = ?

            """, (new_owner, service_id))

            return cursor.rowcount > 0


# ==========================================
# DELETE - REMOVE UNUSED SERVICE
# ==========================================

def delete_unused_service(service_id):

    with closing(get_connection()) as connection:

        with connection:

            cursor = connection.execute("""

                DELETE FROM services

                WHERE service_id = ?

                AND NOT EXISTS (
                    SELECT 1
                    FROM service_health
                    WHERE service_id = services.service_id
                )

                AND NOT EXISTS (
                    SELECT 1
                    FROM execution_logs
                    WHERE service_id = services.service_id
                )

                AND NOT EXISTS (
                    SELECT 1
                    FROM incidents
                    WHERE service_id = services.service_id
                )

            """, (service_id,))

            return cursor.rowcount > 0


# ==========================================
# REPOSITORY TEST
# ==========================================

if __name__ == "__main__":

    services = get_services()

    print(f"Total registered services: {len(services)}")

    print("-" * 60)

    for service in services:

        print(
            service["service_id"],
            service["service_name"],
            service["service_type"],
            service["owner"],
            sep=" | "
        )
