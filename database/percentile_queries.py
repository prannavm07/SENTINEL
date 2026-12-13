
from contextlib import closing
from collections import defaultdict

from database.connection import get_connection


# ==========================================
# PERCENTILE CALCULATION
# ==========================================

def calculate_percentile(values, percentile):

    if not 0 <= percentile <= 100:

        raise ValueError(
            "Percentile must be between 0 and 100."
        )

    if not values:

        return None

    sorted_values = sorted(values)

    position = (
        (len(sorted_values) - 1)
        * percentile / 100
    )

    lower_index = int(position)

    upper_index = min(
        lower_index + 1,
        len(sorted_values) - 1
    )

    fraction = position - lower_index

    result = (
        sorted_values[lower_index]
        + fraction * (
            sorted_values[upper_index]
            - sorted_values[lower_index]
        )
    )

    return round(result, 2)


# ==========================================
# RETRIEVE HISTORICAL LATENCY RECORDS
# ==========================================

def get_latency_records(hours=168, service_id=None):

    if hours <= 0:
        raise ValueError("Hours must be positive.")

    period = f"-{hours} hours"

    query = """

        SELECT

            s.service_id,
            s.service_name,
            s.service_type,
            h.latency_ms,
            h.health_status,
            h.recorded_at

        FROM service_health h

        INNER JOIN services s
            ON h.service_id = s.service_id

        WHERE h.recorded_at >= datetime('now', ?)
          AND h.recorded_at <= datetime('now')
          AND h.latency_ms IS NOT NULL

    """

    parameters = [period]

    if service_id is not None:

        query += " AND s.service_id = ?"

        parameters.append(service_id)

    query += " ORDER BY h.recorded_at"

    with closing(get_connection()) as connection:

        records = connection.execute(
            query,
            parameters
        ).fetchall()

        return [dict(record) for record in records]


# ==========================================
# SUMMARISE LATENCY MEASUREMENTS
# ==========================================

def summarise_latency(values):

    if not values:

        return {
            "sample_count": 0,
            "average_latency_ms": None,
            "minimum_latency_ms": None,
            "maximum_latency_ms": None,
            "p50_latency_ms": None,
            "p95_latency_ms": None,
            "p99_latency_ms": None
        }

    return {

        "sample_count": len(values),

        "average_latency_ms": round(
            sum(values) / len(values), 2
        ),

        "minimum_latency_ms": min(values),

        "maximum_latency_ms": max(values),

        "p50_latency_ms": calculate_percentile(
            values, 50
        ),

        "p95_latency_ms": calculate_percentile(
            values, 95
        ),

        "p99_latency_ms": calculate_percentile(
            values, 99
        )

    }


# ==========================================
# PORTFOLIO LATENCY SUMMARY
# ==========================================

def get_latency_percentiles(hours=168, service_id=None):

    records = get_latency_records(
        hours,
        service_id
    )

    values = [
        record["latency_ms"]
        for record in records
    ]

    return summarise_latency(values)


# ==========================================
# SERVICE LEVEL LATENCY SUMMARY
# ==========================================

def get_service_latency_percentiles(hours=168):

    records = get_latency_records(hours)

    grouped_records = defaultdict(list)

    service_details = {}

    for record in records:

        service_id = record["service_id"]

        grouped_records[service_id].append(
            record["latency_ms"]
        )

        service_details[service_id] = {
            "service_id": service_id,
            "service_name": record["service_name"],
            "service_type": record["service_type"]
        }

    results = []

    for service_id, values in grouped_records.items():

        summary = summarise_latency(values)

        result = {
            **service_details[service_id],
            **summary
        }

        results.append(result)

    return sorted(
        results,
        key=lambda row: row["p95_latency_ms"],
        reverse=True
    )


# ==========================================
# HOURLY LATENCY TREND
# ==========================================

def get_latency_percentile_trend(hours=168, service_id=None):

    records = get_latency_records(
        hours,
        service_id
    )

    hourly_records = defaultdict(list)

    for record in records:

        hour = record["recorded_at"][:13] + ":00:00"

        hourly_records[hour].append(
            record["latency_ms"]
        )

    results = []

    for hour in sorted(hourly_records):

        summary = summarise_latency(
            hourly_records[hour]
        )

        results.append({
            "hour": hour,
            **summary
        })

    return results


# ==========================================
# TEST PERCENTILE QUERIES
# ==========================================

if __name__ == "__main__":

    print("\nPORTFOLIO LATENCY - LAST 7 DAYS")
    print("=" * 60)

    summary = get_latency_percentiles()

    for key, value in summary.items():

        print(f"{key}: {value}")

    print("\nSERVICE LATENCY RANKING")
    print("=" * 60)

    services = get_service_latency_percentiles()

    for service in services:

        print(
            service["service_name"],
            f'P50: {service["p50_latency_ms"]} ms',
            f'P95: {service["p95_latency_ms"]} ms',
            f'P99: {service["p99_latency_ms"]} ms',
            sep=" | "
        )

    print("\nHOURLY PERCENTILE TREND")
    print("=" * 60)

    trend = get_latency_percentile_trend()

    print("Hourly records:", len(trend))

    for record in trend[-3:]:

        print(record)

    print("\nPercentile queries completed successfully.")
