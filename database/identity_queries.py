
import random

from contextlib import closing
from datetime import datetime, timedelta, timezone, date

from database.connection import get_connection
from database.queries import LATEST_HEALTH_CTE


# ==========================================
# SYNTHETIC AGENT CONFIGURATION
# ==========================================

AGENT_PROFILES = [

    (
        "Customer Knowledge Agent",
        "demo-knowledge-v1",
        "1.2.0",
        1200, 350,
        2.00, 8.00
    ),

    (
        "Document Processing Agent",
        "demo-document-v1",
        "2.1.0",
        3500, 800,
        3.00, 12.00
    )

]


# ==========================================
# SYNTHETIC SERVICE ACCOUNTS
# ==========================================

# Service, account name, account type,
# permission scope, days to expiry,
# days to next access review.

ACCOUNT_PROFILES = [

    (
        "Microsoft 365 Copilot",
        "svc-copilot",
        "Service Principal",
        "Read Knowledge",
        65, 30
    ),

    (
        "Billing Automation",
        "svc-billing-rpa",
        "Robot Account",
        "Billing Read/Write",
        5, 20
    ),

    (
        "Customer Knowledge Agent",
        "svc-knowledge-agent",
        "Service Principal",
        "Knowledge Read",
        45, -3
    ),

    (
        "Power Automate",
        "svc-power-automate",
        "Service Principal",
        "Workflow Execute",
        18, 25
    ),

    (
        "Document Processing Agent",
        "svc-document-agent",
        "Service Principal",
        "Document Processing",
        -1, 15
    ),

    (
        "Data Refresh Pipeline",
        "svc-data-refresh",
        "Service Account",
        "Dataset Refresh",
        80, 40
    )

]


# ==========================================
# DATABASE INITIALISATION
# ==========================================

def initialise_identity_tables():

    today = datetime.now(timezone.utc).date()

    with closing(get_connection()) as connection:

        with connection:

            connection.execute("BEGIN")

            connection.execute("""

                CREATE TABLE IF NOT EXISTS agent_profiles (

                    service_id INTEGER PRIMARY KEY,

                    model_name TEXT NOT NULL,

                    model_version TEXT NOT NULL,

                    input_token_base INTEGER NOT NULL,

                    output_token_base INTEGER NOT NULL,

                    input_rate_gbp REAL NOT NULL,

                    output_rate_gbp REAL NOT NULL,

                    FOREIGN KEY (service_id)
                        REFERENCES services(service_id)

                )

            """)

            connection.execute("""

                CREATE TABLE IF NOT EXISTS service_accounts (

                    service_id INTEGER PRIMARY KEY,

                    account_name TEXT NOT NULL UNIQUE,

                    account_type TEXT NOT NULL,

                    permission_scope TEXT NOT NULL,

                    credential_expiry TEXT NOT NULL,

                    last_rotated TEXT NOT NULL,

                    review_due TEXT NOT NULL,

                    FOREIGN KEY (service_id)
                        REFERENCES services(service_id)

                )

            """)

            connection.execute("""

                CREATE TABLE IF NOT EXISTS account_events (

                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,

                    service_id INTEGER NOT NULL,

                    action TEXT NOT NULL,

                    old_value TEXT,

                    new_value TEXT,

                    event_at TEXT DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (service_id)
                        REFERENCES service_accounts(service_id)

                )

            """)

            # Insert agent profiles

            for profile in AGENT_PROFILES:

                name = profile[0]

                connection.execute("""

                    INSERT INTO agent_profiles (

                        service_id,
                        model_name,
                        model_version,
                        input_token_base,
                        output_token_base,
                        input_rate_gbp,
                        output_rate_gbp

                    )

                    SELECT service_id, ?, ?, ?, ?, ?, ?

                    FROM services

                    WHERE service_name = ?
                      AND service_type = 'AI Agent'

                    ON CONFLICT(service_id) DO NOTHING

                """, (*profile[1:], name))

            # Insert account profiles

            for account in ACCOUNT_PROFILES:

                name, identity, kind, scope, expiry, review = account

                expiry_date = today + timedelta(days=expiry)

                rotated_date = expiry_date - timedelta(days=90)

                review_date = today + timedelta(days=review)

                connection.execute("""

                    INSERT INTO service_accounts (

                        service_id,
                        account_name,
                        account_type,
                        permission_scope,
                        credential_expiry,
                        last_rotated,
                        review_due

                    )

                    SELECT service_id, ?, ?, ?, ?, ?, ?

                    FROM services

                    WHERE service_name = ?

                    ON CONFLICT(service_id) DO NOTHING

                """, (

                    identity,
                    kind,
                    scope,
                    expiry_date.isoformat(),
                    rotated_date.isoformat(),
                    review_date.isoformat(),
                    name

                ))

    print("Identity tables initialised successfully.")


# ==========================================
# SYNTHETIC TOKEN & COST ESTIMATION
# ==========================================

def estimate_usage(record):

    if record["execution_status"] != "Success":

        return {

            "input_tokens": None,

            "output_tokens": None,

            "estimated_cost_gbp": None

        }

    # Stable estimates for each execution ID

    rng = random.Random(record["execution_id"])

    input_tokens = round(

        record["input_token_base"]
        * rng.uniform(0.6, 1.4)

    )

    output_tokens = round(

        record["output_token_base"]
        * rng.uniform(0.6, 1.4)

    )

    cost = (

        input_tokens * record["input_rate_gbp"]

        + output_tokens * record["output_rate_gbp"]

    ) / 1_000_000

    return {

        "input_tokens": input_tokens,

        "output_tokens": output_tokens,

        "estimated_cost_gbp": cost

    }


# ==========================================
# RETRIEVE AGENT TELEMETRY
# ==========================================

def get_agent_data(hours=168):

    if hours <= 0:

        raise ValueError("Hours must be positive.")

    period = f"-{hours} hours"

    with closing(get_connection()) as connection:

        connection.execute("BEGIN")

        profiles = connection.execute(

            LATEST_HEALTH_CTE + """

                SELECT

                    c.service_id,
                    c.service_name,
                    c.health_status,
                    c.owner,
                    p.model_name,
                    p.model_version,
                    p.input_rate_gbp,
                    p.output_rate_gbp

                FROM current_health c

                INNER JOIN agent_profiles p
                    ON c.service_id = p.service_id

                ORDER BY c.service_name

            """

        ).fetchall()

        executions = connection.execute("""

            SELECT

                e.execution_id,
                e.service_id,
                s.service_name,
                e.execution_status,
                e.duration_ms,
                e.error_message,
                e.executed_at,
                p.model_name,
                p.model_version,
                p.input_token_base,
                p.output_token_base,
                p.input_rate_gbp,
                p.output_rate_gbp

            FROM execution_logs e

            INNER JOIN services s
                ON e.service_id = s.service_id

            INNER JOIN agent_profiles p
                ON e.service_id = p.service_id

            WHERE e.executed_at >= datetime('now', ?)
              AND e.executed_at <= datetime('now')

            ORDER BY e.executed_at, e.execution_id

        """, (period,)).fetchall()

    records = []

    for row in executions:

        record = dict(row)

        usage = estimate_usage(record)

        records.append({

            **record,

            **usage

        })

    return {

        "profiles": [dict(row) for row in profiles],

        "executions": records

    }


# ==========================================
# ACCOUNT HEALTH CLASSIFICATION
# ==========================================

def classify_account(expiry_days, review_days,
                     auth_failures, executions):

    if expiry_days <= 0 or auth_failures >= 3:

        return "Critical"

    if expiry_days <= 30:

        return "Warning"

    if review_days <= 0 or auth_failures > 0:

        return "Warning"

    if executions == 0:

        return "Unknown"

    return "Healthy"


# ==========================================
# ACCOUNT HEALTH REPORT
# ==========================================

def get_account_data():

    today = datetime.now(timezone.utc).date()

    with closing(get_connection()) as connection:

        rows = connection.execute("""

            SELECT

                a.*,
                s.service_name,
                s.owner,

                COUNT(e.execution_id)
                    AS executions_24h,

                COUNT(CASE

                    WHEN e.execution_status IN (
                        'Failed', 'Timeout'
                    )

                    AND LOWER(
                        COALESCE(e.error_message, '')
                    ) LIKE '%authentication%'

                    THEN 1

                END) AS auth_failures_24h

            FROM service_accounts a

            INNER JOIN services s
                ON a.service_id = s.service_id

            LEFT JOIN execution_logs e

                ON a.service_id = e.service_id

                AND e.executed_at >=
                    datetime('now', '-24 hours')

                AND e.executed_at <= datetime('now')

            GROUP BY a.service_id

            ORDER BY a.account_name

        """).fetchall()

    results = []

    for row in rows:

        account = dict(row)

        expiry = date.fromisoformat(
            account["credential_expiry"]
        )

        review = date.fromisoformat(
            account["review_due"]
        )

        expiry_days = (expiry - today).days

        review_days = (review - today).days

        account["days_to_expiry"] = expiry_days

        account["days_to_review"] = review_days

        account["account_health"] = classify_account(

            expiry_days,

            review_days,

            account["auth_failures_24h"],

            account["executions_24h"]

        )

        results.append(account)

    return results


# ==========================================
# SIMULATED ACCOUNT LIFECYCLE ACTIONS
# ==========================================

def perform_account_action(service_id, action):

    today = datetime.now(timezone.utc).date()

    with closing(get_connection()) as connection:

        with connection:

            connection.execute("BEGIN IMMEDIATE")

            account = connection.execute("""

                SELECT *
                FROM service_accounts
                WHERE service_id = ?

            """, (service_id,)).fetchone()

            if account is None:

                raise ValueError("Account not found.")

            if action == "Rotate credential":

                old_value = account["credential_expiry"]

                new_value = (
                    today + timedelta(days=90)
                ).isoformat()

                connection.execute("""

                    UPDATE service_accounts

                    SET credential_expiry = ?,
                        last_rotated = ?

                    WHERE service_id = ?

                """, (

                    new_value,

                    today.isoformat(),

                    service_id

                ))

            elif action == "Review permissions":

                old_value = account["review_due"]

                new_value = (
                    today + timedelta(days=90)
                ).isoformat()

                connection.execute("""

                    UPDATE service_accounts

                    SET review_due = ?

                    WHERE service_id = ?

                """, (new_value, service_id))

            else:

                raise ValueError("Unsupported action.")

            # Persist the audit event in the same transaction

            connection.execute("""

                INSERT INTO account_events (

                    service_id,
                    action,
                    old_value,
                    new_value

                )

                VALUES (?, ?, ?, ?)

            """, (

                service_id,

                action,

                old_value,

                new_value

            ))


# ==========================================
# ACCOUNT AUDIT HISTORY
# ==========================================

def get_account_events():

    with closing(get_connection()) as connection:

        rows = connection.execute("""

            SELECT

                e.event_at,
                a.account_name,
                e.action,
                e.old_value,
                e.new_value

            FROM account_events e

            INNER JOIN service_accounts a
                ON e.service_id = a.service_id

            ORDER BY e.event_id DESC

            LIMIT 100

        """).fetchall()

        return [dict(row) for row in rows]


# ==========================================
# INITIALISATION AND TESTING
# ==========================================

if __name__ == "__main__":

    initialise_identity_tables()

    agents = get_agent_data()

    accounts = get_account_data()

    print("Registered agents:", len(agents["profiles"]))

    print("Agent executions:", len(agents["executions"]))

    print("Service accounts:", len(accounts))

    print("\nACCOUNT HEALTH REPORT")

    for account in accounts:

        print(

            account["account_name"],

            account["account_health"],

            account["days_to_expiry"],

            sep=" | "

        )
