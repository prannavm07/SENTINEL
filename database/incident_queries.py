
from contextlib import closing

from database.connection import get_connection
from database.queries import LATEST_HEALTH_CTE


# ==========================================
# CONFIGURATION
# ==========================================

PRIORITIES = {
    "Critical": "P1",
    "High": "P2",
    "Medium": "P3",
    "Low": "P4"
}

SEVERITY_RANK = {
    "Low": 1,
    "Medium": 2,
    "High": 3,
    "Critical": 4
}


# ==========================================
# DATABASE INITIALISATION
# ==========================================

def initialise_incident_tables():

    with closing(get_connection()) as c:
        with c:

            c.execute("BEGIN IMMEDIATE")

            c.execute("""

                CREATE TABLE IF NOT EXISTS incident_details (

                    incident_id INTEGER PRIMARY KEY,

                    assigned_to TEXT NOT NULL,

                    source TEXT NOT NULL,

                    first_observed_at TEXT,

                    detected_at TEXT,

                    last_checked_at TEXT,

                    recovered_at TEXT,

                    resolution_note TEXT,

                    FOREIGN KEY (incident_id)
                        REFERENCES incidents(incident_id)

                )

            """)

            c.execute("""

                CREATE TABLE IF NOT EXISTS incident_events (

                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,

                    incident_id INTEGER NOT NULL,

                    event_type TEXT NOT NULL,

                    actor TEXT NOT NULL,

                    message TEXT NOT NULL,

                    event_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (incident_id)
                        REFERENCES incidents(incident_id)

                )

            """)

            c.execute("""

                CREATE TABLE IF NOT EXISTS incident_monitor_state (

                    service_id INTEGER PRIMARY KEY,

                    healthy_streak INTEGER NOT NULL DEFAULT 0,

                    degraded_streak INTEGER NOT NULL DEFAULT 0,

                    critical_streak INTEGER NOT NULL DEFAULT 0,

                    first_abnormal_at TEXT,

                    FOREIGN KEY (service_id)
                        REFERENCES services(service_id)

                )

            """)

            # Preserve any previously registered incidents

            c.execute("""

                INSERT INTO incident_details (
                    incident_id,
                    assigned_to,
                    source
                )

                SELECT
                    i.incident_id,
                    s.owner,
                    'Manual'

                FROM incidents i

                JOIN services s
                    ON i.service_id = s.service_id

                WHERE NOT EXISTS (

                    SELECT 1
                    FROM incident_details d
                    WHERE d.incident_id = i.incident_id

                )

            """)

            c.execute("""

                CREATE INDEX IF NOT EXISTS
                idx_incident_service_status

                ON incidents(service_id, status)

            """)

            c.execute("""

                CREATE INDEX IF NOT EXISTS
                idx_incident_events

                ON incident_events(incident_id, event_id)

            """)

    print("Incident management tables initialised.")


# ==========================================
# INCIDENT AUDIT EVENTS
# ==========================================

def add_event(c, incident_id, event_type, actor, message):

    c.execute("""

        INSERT INTO incident_events (
            incident_id,
            event_type,
            actor,
            message
        )

        VALUES (?, ?, ?, ?)

    """, (
        incident_id,
        event_type,
        actor,
        message
    ))


# ==========================================
# RETRIEVE ACTIVE INCIDENT
# ==========================================

def find_active_incident(c, service_id):

    return c.execute("""

        SELECT i.*, d.source, d.recovered_at

        FROM incidents i

        LEFT JOIN incident_details d
            ON i.incident_id = d.incident_id

        WHERE i.service_id = ?

          AND i.status IN ('Open', 'Investigating')

        ORDER BY i.incident_id DESC

        LIMIT 1

    """, (service_id,)).fetchone()


# ==========================================
# CREATE INCIDENT
# ==========================================

def create_incident(
    c, service_id, severity, description,
    source, first_observed=None
):

    service = c.execute("""

        SELECT owner
        FROM services
        WHERE service_id = ?

    """, (service_id,)).fetchone()

    if service is None:
        raise ValueError("Service not found.")

    cursor = c.execute("""

        INSERT INTO incidents (
            service_id,
            severity,
            status,
            description
        )

        VALUES (?, ?, 'Open', ?)

    """, (
        service_id,
        severity,
        description
    ))

    incident_id = cursor.lastrowid

    c.execute("""

        INSERT INTO incident_details (
            incident_id,
            assigned_to,
            source,
            first_observed_at,
            detected_at
        )

        VALUES (
            ?, ?, ?, ?,
            CASE
                WHEN ? = 'Automatic'
                THEN CURRENT_TIMESTAMP
                ELSE NULL
            END
        )

    """, (
        incident_id,
        service["owner"],
        source,
        first_observed,
        source
    ))

    add_event(
        c,
        incident_id,
        "Created",
        "Monitoring Engine"
        if source == "Automatic"
        else "Demo Operator",
        description
    )

    return incident_id


# ==========================================
# AUTOMATIC INCIDENT DETECTION
# ==========================================

def process_incident(c, record):

    service_id = record["service_id"]
    status = record["health_status"]
    timestamp = record["recorded_at"]

    state = c.execute("""

        SELECT *
        FROM incident_monitor_state
        WHERE service_id = ?

    """, (service_id,)).fetchone()

    healthy = state["healthy_streak"] if state else 0
    degraded = state["degraded_streak"] if state else 0
    critical = state["critical_streak"] if state else 0

    first_abnormal = (
        state["first_abnormal_at"]
        if state else None
    )

    # --------------------------------------
    # CONSECUTIVE CHECK TRACKING
    # --------------------------------------

    if status == "Healthy":

        healthy += 1
        degraded = 0
        critical = 0
        first_abnormal = None

    elif status == "Degraded":

        degraded += 1
        healthy = 0
        critical = 0

        first_abnormal = (
            first_abnormal or timestamp
        )

    elif status == "Critical":

        critical += 1
        healthy = 0
        degraded = 0

        first_abnormal = (
            first_abnormal or timestamp
        )

    else:

        healthy = 0
        degraded = 0
        critical = 0

    c.execute("""

        INSERT INTO incident_monitor_state (
            service_id,
            healthy_streak,
            degraded_streak,
            critical_streak,
            first_abnormal_at
        )

        VALUES (?, ?, ?, ?, ?)

        ON CONFLICT(service_id) DO UPDATE SET

            healthy_streak = excluded.healthy_streak,

            degraded_streak = excluded.degraded_streak,

            critical_streak = excluded.critical_streak,

            first_abnormal_at = excluded.first_abnormal_at

    """, (
        service_id,
        healthy,
        degraded,
        critical,
        first_abnormal
    ))

    # --------------------------------------
    # SEVERITY CLASSIFICATION
    # --------------------------------------

    severity = None

    error = record.get("error_message") or ""

    if status == "Critical":

        if "authentication" in error.lower() or critical >= 2:

            severity = "Critical"

        else:

            severity = "High"

    elif status == "Degraded" and degraded >= 2:

        severity = "Medium"

    description = (
        f'{record["service_name"]} | '
        f'Health: {status} | '
        f'Latency: {record["latency_ms"]} ms | '
        f'Execution: {record["execution_status"]}'
    )

    if error:
        description += f" | Error: {error}"

    active = find_active_incident(c, service_id)

    # --------------------------------------
    # CREATE NEW INCIDENT
    # --------------------------------------

    if active is None:

        if severity is None:
            return None

        incident_id = create_incident(
            c,
            service_id,
            severity,
            description,
            "Automatic",
            first_abnormal
        )

        c.execute("""

            UPDATE incident_details

            SET last_checked_at = ?

            WHERE incident_id = ?

        """, (timestamp, incident_id))

        return {
            "incident_id": incident_id,
            "event": "Created",
            "severity": severity
        }

    incident_id = active["incident_id"]

    # --------------------------------------
    # UPDATE EXISTING INCIDENT
    # --------------------------------------

    c.execute("""

        UPDATE incident_details

        SET last_checked_at = ?

        WHERE incident_id = ?

    """, (timestamp, incident_id))

    source = active["source"]

    # Convert a manual advisory into an automated
    # incident if monitoring confirms a failure.

    if severity is not None and source != "Automatic":

        c.execute("""

            UPDATE incident_details

            SET source = 'Automatic',

                first_observed_at = ?,

                detected_at = CURRENT_TIMESTAMP,

                recovered_at = NULL

            WHERE incident_id = ?

        """, (first_abnormal, incident_id))

        source = "Automatic"

        add_event(
            c,
            incident_id,
            "Detection confirmed",
            "Monitoring Engine",
            description
        )

    # --------------------------------------
    # ESCALATE EXISTING INCIDENT
    # --------------------------------------

    if severity is not None:

        if (
            SEVERITY_RANK[severity]
            > SEVERITY_RANK[active["severity"]]
        ):

            c.execute("""

                UPDATE incidents

                SET severity = ?

                WHERE incident_id = ?

            """, (severity, incident_id))

            add_event(
                c,
                incident_id,
                "Escalated",
                "Monitoring Engine",
                f'{active["severity"]} -> {severity}. '
                + description
            )

    # --------------------------------------
    # RECOVERY DETECTION
    # --------------------------------------

    if source == "Automatic":

        if status == "Healthy" and healthy >= 2:

            if active["recovered_at"] is None:

                c.execute("""

                    UPDATE incident_details

                    SET recovered_at = ?

                    WHERE incident_id = ?

                """, (timestamp, incident_id))

                add_event(
                    c,
                    incident_id,
                    "Recovery detected",
                    "Monitoring Engine",
                    "Two consecutive healthy checks. "
                    "Ready for operator validation."
                )

        elif status != "Healthy":

            if active["recovered_at"] is not None:

                c.execute("""

                    UPDATE incident_details

                    SET recovered_at = NULL

                    WHERE incident_id = ?

                """, (incident_id,))

                add_event(
                    c,
                    incident_id,
                    "Recovery revoked",
                    "Monitoring Engine",
                    description
                )

    return {
        "incident_id": incident_id,
        "event": "Updated",
        "severity": severity or active["severity"]
    }


# ==========================================
# MANUAL ADVISORY INCIDENT
# ==========================================

def create_manual_incident(service_id, description):

    description = description.strip()

    if not description:
        raise ValueError("Description is required.")

    with closing(get_connection()) as c:
        with c:

            c.execute("BEGIN IMMEDIATE")

            if find_active_incident(c, service_id):

                raise ValueError(
                    "This service already has "
                    "an active incident."
                )

            return create_incident(
                c,
                service_id,
                "Low",
                description,
                "Manual"
            )


# ==========================================
# INCIDENT REGISTER
# ==========================================

def get_incidents():

    with closing(get_connection()) as c:

        rows = c.execute(

            LATEST_HEALTH_CTE + """

                SELECT

                    i.*,

                    s.service_name,

                    s.service_type,

                    s.owner,

                    s.health_status AS current_health,

                    d.assigned_to,

                    d.source,

                    d.first_observed_at,

                    d.detected_at,

                    d.last_checked_at,

                    d.recovered_at,

                    d.resolution_note,

                    ROUND(

                        (
                            julianday(
                                COALESCE(
                                    i.resolved_at,
                                    CURRENT_TIMESTAMP
                                )
                            )

                            - julianday(i.created_at)

                        ) * 1440,

                        2

                    ) AS age_minutes

                FROM incidents i

                JOIN current_health s
                    ON i.service_id = s.service_id

                LEFT JOIN incident_details d
                    ON i.incident_id = d.incident_id

                ORDER BY

                    CASE i.status
                        WHEN 'Resolved' THEN 1
                        ELSE 0
                    END,

                    CASE i.severity
                        WHEN 'Critical' THEN 1
                        WHEN 'High' THEN 2
                        WHEN 'Medium' THEN 3
                        ELSE 4
                    END,

                    i.created_at DESC,

                    i.incident_id DESC

            """

        ).fetchall()

    results = []

    for row in rows:

        item = dict(row)

        item["priority"] = PRIORITIES[item["severity"]]

        item["reference"] = (
            f'INC-{item["incident_id"]:04d}'
        )

        results.append(item)

    return results


# ==========================================
# INCIDENT SUMMARY
# ==========================================

def get_incident_summary(incidents=None):

    if incidents is None:
        incidents = get_incidents()

    active = [
        i for i in incidents
        if i["status"] != "Resolved"
    ]

    resolved = [
        i for i in incidents
        if i["status"] == "Resolved"
    ]

    return {

        "total": len(incidents),

        "active": len(active),

        "open": sum(
            i["status"] == "Open"
            for i in active
        ),

        "investigating": sum(
            i["status"] == "Investigating"
            for i in active
        ),

        "critical": sum(
            i["severity"] == "Critical"
            for i in active
        ),

        "recovery_ready": sum(
            bool(i["recovered_at"])
            for i in active
        ),

        "resolved": len(resolved)

    }


# ==========================================
# INCIDENT PERFORMANCE METRICS
# ==========================================

def get_incident_metrics():

    with closing(get_connection()) as c:

        row = c.execute("""

            SELECT

                ROUND(AVG(

                    CASE

                        WHEN d.source = 'Automatic'

                        AND d.detected_at IS NOT NULL

                        AND d.first_observed_at IS NOT NULL

                        THEN (

                            julianday(d.detected_at)

                            - julianday(d.first_observed_at)

                        ) * 86400

                    END

                ), 2) AS mttd_seconds,

                ROUND(AVG(

                    CASE

                        WHEN i.status = 'Resolved'

                        AND d.source = 'Automatic'

                        AND i.resolved_at IS NOT NULL

                        AND d.detected_at IS NOT NULL

                        THEN (

                            julianday(i.resolved_at)

                            - julianday(d.detected_at)

                        ) * 1440

                    END

                ), 2) AS mttr_minutes,

                COUNT(CASE

                    WHEN i.status = 'Resolved'

                    AND d.source = 'Automatic'

                    THEN 1

                END) AS resolved_sample_count

            FROM incidents i

            JOIN incident_details d
                ON i.incident_id = d.incident_id

        """).fetchone()

    return dict(row)


# ==========================================
# OPERATOR INCIDENT ACTIONS
# ==========================================

def update_incident(
    incident_id, action, value="", note=""
):

    note = note.strip()
    value = value.strip()

    with closing(get_connection()) as c:
        with c:

            c.execute("BEGIN IMMEDIATE")

            incident = c.execute("""

                SELECT i.*, d.source, d.recovered_at

                FROM incidents i

                LEFT JOIN incident_details d
                    ON i.incident_id = d.incident_id

                WHERE i.incident_id = ?

            """, (incident_id,)).fetchone()

            if incident is None:

                raise ValueError("Incident not found.")

            if incident["status"] == "Resolved":

                raise ValueError(
                    "Resolved incidents cannot be modified."
                )

            if action == "Investigate":

                if incident["status"] != "Open":

                    raise ValueError(
                        "Incident is already investigating."
                    )

                c.execute("""

                    UPDATE incidents

                    SET status = 'Investigating'

                    WHERE incident_id = ?

                """, (incident_id,))

                message = note or "Investigation started."

            elif action == "Assign":

                if not value:

                    raise ValueError(
                        "An assigned team is required."
                    )

                c.execute("""

                    UPDATE incident_details

                    SET assigned_to = ?

                    WHERE incident_id = ?

                """, (value, incident_id))

                message = f"Assigned to {value}."

                if note:
                    message += " " + note

            elif action == "Add note":

                if not note:

                    raise ValueError(
                        "Investigation note is required."
                    )

                message = note

            elif action == "Resolve":

                if incident["status"] != "Investigating":

                    raise ValueError(
                        "Start investigation before resolving."
                    )

                if not note:

                    raise ValueError(
                        "A resolution note is required."
                    )

                if (
                    incident["source"] == "Automatic"
                    and not incident["recovered_at"]
                ):

                    raise ValueError(
                        "Recovery has not been validated."
                    )

                c.execute("""

                    UPDATE incidents

                    SET status = 'Resolved',

                        resolved_at = CURRENT_TIMESTAMP

                    WHERE incident_id = ?

                """, (incident_id,))

                c.execute("""

                    UPDATE incident_details

                    SET resolution_note = ?

                    WHERE incident_id = ?

                """, (note, incident_id))

                message = note

            else:

                raise ValueError("Unsupported action.")

            add_event(
                c,
                incident_id,
                action,
                "Demo Operator",
                message
            )


# ==========================================
# INCIDENT TIMELINE
# ==========================================

def get_incident_events(incident_id):

    with closing(get_connection()) as c:

        rows = c.execute("""

            SELECT

                event_at,

                event_type,

                actor,

                message

            FROM incident_events

            WHERE incident_id = ?

            ORDER BY event_id

        """, (incident_id,)).fetchall()

    return [dict(row) for row in rows]


# ==========================================
# EXECUTION EVIDENCE
# ==========================================

def get_incident_evidence(incident_id):

    with closing(get_connection()) as c:

        rows = c.execute("""

            SELECT

                e.execution_id,

                e.executed_at,

                e.execution_status,

                e.duration_ms,

                e.error_message

            FROM incidents i

            LEFT JOIN incident_details d
                ON i.incident_id = d.incident_id

            JOIN execution_logs e
                ON i.service_id = e.service_id

            WHERE i.incident_id = ?

              AND e.executed_at >= datetime(

                    COALESCE(
                        d.first_observed_at,
                        i.created_at
                    ),

                    '-10 minutes'

              )

              AND e.executed_at <= COALESCE(
                    i.resolved_at,
                    CURRENT_TIMESTAMP
              )

            ORDER BY e.executed_at DESC,
                     e.execution_id DESC

            LIMIT 100

        """, (incident_id,)).fetchall()

    return [dict(row) for row in rows]


# ==========================================
# UPSTREAM DEPENDENCY EVIDENCE
# ==========================================

def get_upstream_dependencies(service_id):

    with closing(get_connection()) as c:

        rows = c.execute(

            LATEST_HEALTH_CTE + """

                SELECT

                    s.service_name,

                    s.health_status,

                    s.latency_ms,

                    s.recorded_at

                FROM service_dependencies d

                JOIN current_health s

                    ON d.upstream_service_id = s.service_id

                WHERE d.dependent_service_id = ?

                ORDER BY s.service_name

            """

        , (service_id,)).fetchall()

    return [dict(row) for row in rows]


# ==========================================
# INITIALISATION
# ==========================================

if __name__ == "__main__":

    initialise_incident_tables()

    print(get_incident_summary())

    print(get_incident_metrics())
