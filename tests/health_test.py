
import argparse
from contextlib import closing

from database.connection import get_connection


# ==========================================
# DATABASE INTEGRITY CHECKS
# ==========================================

def check_database():

    with closing(get_connection()) as connection:

        integrity = connection.execute(
            "PRAGMA integrity_check"
        ).fetchall()

        violations = connection.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

        if all(row[0] == "ok" for row in integrity):
            print("PASS: Database integrity check.")
        else:
            raise RuntimeError("Database integrity check failed.")

        if not violations:
            print("PASS: No foreign key violations.")
        else:
            raise RuntimeError("Foreign key violations detected.")


# ==========================================
# SIMULATE SERVICE HEALTH
# ==========================================

def simulate_health(status, latency):

    with closing(get_connection()) as connection:

        with connection:

            service = connection.execute("""

                SELECT service_id
                FROM services
                WHERE service_name = ?

            """, ("Billing Automation",)).fetchone()

            if service is None:

                raise ValueError("Billing Automation not found.")

            connection.execute("""

                INSERT INTO service_health (
                    service_id,
                    health_status,
                    latency_ms
                )

                VALUES (?, ?, ?)

            """, (
                service["service_id"],
                status,
                latency
            ))

    print("Health record inserted successfully.")
    print("Service: Billing Automation")
    print(f"Status: {status}")
    print(f"Latency: {latency} ms")


# ==========================================
# COMMAND LINE INTERFACE
# ==========================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="SENTINEL database health testing"
    )

    parser.add_argument(
        "action",
        choices=["check", "fail", "recover"]
    )

    args = parser.parse_args()

    if args.action == "check":

        check_database()

    elif args.action == "fail":

        simulate_health("Critical", 4800)

    elif args.action == "recover":

        simulate_health("Healthy", 180)
