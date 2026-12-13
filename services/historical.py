
from datetime import datetime, timedelta, timezone
from contextlib import closing

from database.connection import get_connection
from database.repository import get_services

from services.simulator import simulate_service
from services.telemetry import store_telemetry


# ==========================================
# HISTORICAL CONFIGURATION
# ==========================================

HISTORY_DAYS = 7

INTERVAL_MINUTES = 15


# ==========================================
# RETRIEVE EXISTING TIMESTAMPS
# ==========================================

def get_existing_records(start_time, end_time):

    with closing(get_connection()) as connection:

        records = connection.execute("""

            SELECT
                service_id,
                recorded_at AS event_time

            FROM service_health

            WHERE recorded_at >= ?
              AND recorded_at < ?

            UNION

            SELECT
                service_id,
                executed_at AS event_time

            FROM execution_logs

            WHERE executed_at >= ?
              AND executed_at < ?

        """, (
            start_time,
            end_time,
            start_time,
            end_time
        )).fetchall()

        return {
            (row["service_id"], row["event_time"])
            for row in records
        }


# ==========================================
# GENERATE HISTORICAL TELEMETRY
# ==========================================

def generate_history():

    services = get_services()

    if not services:

        print("No registered services found.")

        return 0

    # Start and end at midnight UTC

    end_time = datetime.now(timezone.utc).replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0
    )

    start_time = end_time - timedelta(
        days=HISTORY_DAYS
    )

    timestamp_format = "%Y-%m-%d %H:%M:%S"

    existing_records = get_existing_records(
        start_time.strftime(timestamp_format),
        end_time.strftime(timestamp_format)
    )

    current_time = start_time

    records = []

    skipped = 0

    print("\nSENTINEL HISTORICAL DATA ENGINE")
    print("=" * 60)

    print("Start:", start_time)
    print("End:", end_time)
    print("Services:", len(services))
    print("Interval:", INTERVAL_MINUTES, "minutes")

    # --------------------------------------
    # GENERATE MONITORING CYCLES
    # --------------------------------------

    while current_time < end_time:

        timestamp = current_time.strftime(
            timestamp_format
        )

        for service in services:

            record_key = (
                service["service_id"],
                timestamp
            )

            if record_key in existing_records:

                skipped += 1

                continue

            telemetry = simulate_service(service)

            # Replace current timestamp
            # with the historical timestamp

            telemetry["recorded_at"] = timestamp

            records.append(telemetry)

        current_time += timedelta(
            minutes=INTERVAL_MINUTES
        )

    # --------------------------------------
    # STORE GENERATED RECORDS
    # --------------------------------------

    stored_count = store_telemetry(records)

    print("\nHISTORICAL GENERATION SUMMARY")
    print("=" * 60)

    print("New health records:", stored_count)

    print("New execution logs:", stored_count)

    print("Existing time slots skipped:", skipped)

    print("Total new database records:", stored_count * 2)

    print("\nHistorical telemetry generated successfully.")

    return stored_count


# ==========================================
# EXECUTE HISTORICAL GENERATION
# ==========================================

if __name__ == "__main__":

    generate_history()
