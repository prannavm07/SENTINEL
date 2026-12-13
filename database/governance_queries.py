
import json

from contextlib import closing
from database.connection import get_connection


# ==========================================
# READINESS CRITERIA
# ==========================================

CRITERIA = (
    "Service ownership confirmed",
    "Monitoring and alerting configured",
    "Support runbook available",
    "Recovery procedure documented",
    "Access and security reviewed",
    "Human oversight assessed"
)


# ==========================================
# DATABASE INITIALISATION
# ==========================================

def initialise_governance_tables():

    with closing(get_connection()) as c, c:

        c.execute("BEGIN IMMEDIATE")

        c.execute("""
            CREATE TABLE IF NOT EXISTS simple_readiness (
                service_id INTEGER PRIMARY KEY
                    REFERENCES services(service_id),

                checks_json TEXT NOT NULL,

                evidence TEXT NOT NULL,

                status TEXT NOT NULL
                    CHECK(status IN ('Draft', 'Accepted')),

                updated_by TEXT NOT NULL,

                updated_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS simple_governance_events (

                event_id INTEGER PRIMARY KEY AUTOINCREMENT,

                service_id INTEGER NOT NULL
                    REFERENCES services(service_id),

                category TEXT NOT NULL,

                action TEXT NOT NULL,

                actor TEXT NOT NULL,

                message TEXT NOT NULL,

                event_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            )
        """)


# ==========================================
# AUDIT EVENTS
# ==========================================

def add_event(
    c, service_id, category, action, actor, message
):

    c.execute("""
        INSERT INTO simple_governance_events (
            service_id,
            category,
            action,
            actor,
            message
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        service_id,
        category,
        action,
        actor,
        message
    ))


# ==========================================
# MODEL REGISTRY
# ==========================================

def get_models():

    with closing(get_connection()) as c:

        return [dict(r) for r in c.execute("""

            SELECT
                s.service_id,
                s.service_name,
                s.owner,
                a.model_name,
                a.model_version,
                a.input_rate_gbp,
                a.output_rate_gbp

            FROM agent_profiles a

            JOIN services s
                ON s.service_id = a.service_id

            ORDER BY s.service_name

        """)]


# ==========================================
# MODEL VERSION MANAGEMENT
# ==========================================

def update_model_version(
    service_id, version, actor, note
):

    version = version.strip()
    actor = actor.strip()
    note = note.strip()

    if not all((version, actor, note)):

        raise ValueError(
            "Version, operator and change note are required."
        )

    with closing(get_connection()) as c, c:

        c.execute("BEGIN IMMEDIATE")

        current = c.execute("""

            SELECT model_version

            FROM agent_profiles

            WHERE service_id = ?

        """, (service_id,)).fetchone()

        if current is None:

            raise ValueError("Agent profile not found.")

        old = current["model_version"]

        if old == version:

            raise ValueError("Choose a different version.")

        c.execute("""

            UPDATE agent_profiles

            SET model_version = ?

            WHERE service_id = ?

        """, (version, service_id))

        add_event(
            c,
            service_id,
            "Model",
            "Version changed",
            actor,
            f"{old} -> {version}. {note}"
        )

        # Invalidate existing operational acceptance

        changed = c.execute("""

            UPDATE simple_readiness

            SET status = 'Draft',
                updated_by = ?,
                updated_at = CURRENT_TIMESTAMP

            WHERE service_id = ?

              AND status = 'Accepted'

        """, (actor, service_id))

        if changed.rowcount:

            add_event(
                c,
                service_id,
                "Readiness",
                "Acceptance invalidated",
                actor,
                "Model version changed; reassessment required."
            )


# ==========================================
# SERVICE READINESS
# ==========================================

def get_readiness():

    with closing(get_connection()) as c:

        rows = c.execute("""

            SELECT

                s.service_id,

                s.service_name,

                s.owner,

                r.checks_json,

                r.evidence,

                COALESCE(
                    r.status,
                    'Not assessed'
                ) AS status,

                r.updated_by,

                r.updated_at

            FROM services s

            LEFT JOIN simple_readiness r
                ON s.service_id = r.service_id

            ORDER BY s.service_name

        """).fetchall()

    results = []

    for row in rows:

        item = dict(row)

        item["checks"] = json.loads(
            item.pop("checks_json") or "[]"
        )

        item["completed"] = len(
            set(item["checks"]) & set(CRITERIA)
        )

        results.append(item)

    return results


# ==========================================
# SAVE READINESS ASSESSMENT
# ==========================================

def save_readiness(
    service_id,
    checks,
    evidence,
    actor,
    accept=False
):

    evidence = evidence.strip()
    actor = actor.strip()

    if not actor:

        raise ValueError("Operator name is required.")

    if not set(checks).issubset(CRITERIA):

        raise ValueError("Unknown readiness criterion.")

    checks = [
        item for item in CRITERIA
        if item in checks
    ]

    if accept and (
        len(checks) != len(CRITERIA)
        or not evidence
    ):

        raise ValueError(
            "Complete all criteria and provide "
            "evidence before acceptance."
        )

    status = "Accepted" if accept else "Draft"

    with closing(get_connection()) as c, c:

        c.execute("BEGIN IMMEDIATE")

        c.execute("""

            INSERT INTO simple_readiness (

                service_id,

                checks_json,

                evidence,

                status,

                updated_by

            )

            VALUES (?, ?, ?, ?, ?)

            ON CONFLICT(service_id) DO UPDATE SET

                checks_json = excluded.checks_json,

                evidence = excluded.evidence,

                status = excluded.status,

                updated_by = excluded.updated_by,

                updated_at = CURRENT_TIMESTAMP

        """, (
            service_id,
            json.dumps(checks),
            evidence,
            status,
            actor
        ))

        add_event(
            c,
            service_id,
            "Readiness",
            status,
            actor,
            f"{len(checks)}/{len(CRITERIA)} criteria. {evidence}"
        )


# ==========================================
# GOVERNANCE SUMMARY
# ==========================================

def get_governance_summary():

    with closing(get_connection()) as c:

        return dict(c.execute("""

            SELECT

                (
                    SELECT COUNT(*)
                    FROM services
                ) AS services,

                (
                    SELECT COUNT(*)
                    FROM agent_profiles
                ) AS models,

                (
                    SELECT COUNT(*)
                    FROM simple_readiness
                    WHERE status = 'Accepted'
                ) AS accepted,

                (
                    SELECT COUNT(*)
                    FROM service_accounts
                    WHERE date(credential_expiry)
                          <= date('now')
                ) AS expired,

                (
                    SELECT COUNT(*)
                    FROM incidents
                    WHERE severity = 'Critical'
                      AND status != 'Resolved'
                ) AS critical

        """).fetchone())


# ==========================================
# CENTRALISED AUDIT HISTORY
# ==========================================

def get_audit_events():

    with closing(get_connection()) as c:

        rows = c.execute("""

            SELECT

                g.event_at AS timestamp,

                g.category,

                s.service_name,

                g.action,

                g.actor,

                g.message

            FROM simple_governance_events g

            JOIN services s
                ON s.service_id = g.service_id

            UNION ALL

            SELECT

                e.event_at,

                'Incident',

                s.service_name,

                e.event_type,

                e.actor,

                'INC-' ||
                printf('%04d', i.incident_id) ||
                ': ' || e.message

            FROM incident_events e

            JOIN incidents i
                ON i.incident_id = e.incident_id

            JOIN services s
                ON s.service_id = i.service_id

            UNION ALL

            SELECT

                e.event_at,

                'Account',

                s.service_name,

                e.action,

                'Not recorded',

                COALESCE(e.old_value, '') ||
                ' -> ' ||
                COALESCE(e.new_value, '')

            FROM account_events e

            JOIN services s
                ON s.service_id = e.service_id

            ORDER BY timestamp DESC

            LIMIT 2000

        """).fetchall()

    return [dict(row) for row in rows]


# ==========================================
# INITIALISATION
# ==========================================

if __name__ == "__main__":

    initialise_governance_tables()

    print("Simplified governance tables initialised.")

    print(get_governance_summary())
