
# 🛡️ SENTINEL 2.0
[![Live Demo](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://sentinel-control-centre.streamlit.app)
### Enterprise AI & Automation Operations Control Centre

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-07405E?style=for-the-badge&logo=sqlite&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-3F4F75?style=for-the-badge&logo=plotly&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?style=for-the-badge&logo=pandas&logoColor=white)

## Project Overview

SENTINEL is an independently developed AI and Automation Operations
Control Centre designed to simulate the operational monitoring,
support and governance of enterprise automation services.

The platform provides a centralised interface for monitoring
service availability, execution reliability, AI agent performance,
service accounts, incidents and operational readiness.

It demonstrates how an AI and Automation Centre of Excellence
could proactively identify operational issues, investigate
service failures and maintain visibility across its technology
portfolio.

All operational data is synthetic. The application is a local
proof of concept and is not connected to live enterprise systems.

---

## Business Problem

As organisations increasingly adopt artificial intelligence,
robotic process automation and low-code platforms, maintaining
operational visibility becomes increasingly challenging.

Common operational challenges include:

- Limited visibility across automation platforms.
- Reactive identification of service failures.
- Inconsistent incident management processes.
- Expired service account credentials.
- Limited visibility of AI execution performance and costs.
- Inconsistent operational readiness assessments.
- Fragmented operational audit records.

SENTINEL demonstrates a centralised approach to addressing
these challenges through monitoring, analytics and
operational workflows.

---

## Key Capabilities

### 1. Operational Command Centre

- Portfolio-wide operational visibility.
- Automatic dashboard refresh.
- Monitoring worker heartbeat.
- Service health distribution.
- Priority incident queue.
- Recent execution failures.
- Telemetry freshness monitoring.

### 2. Portfolio Health

- Service performance monitoring.
- Service Level Objectives (SLOs).
- Execution success and failure rates.
- Error budget monitoring.
- Error budget burn rates.
- P50, P95 and P99 latency analysis.
- Historical performance trends.
- Service dependency analysis.

### 3. Agent Health

- AI agent performance monitoring.
- AI model configuration visibility.
- Estimated input and output token consumption.
- Estimated AI operating costs.
- Agent execution reliability.
- Failure investigation.

### 4. Account Health

- Simulated service account inventory.
- Credential expiry monitoring.
- Authentication failure analysis.
- Permission review tracking.
- Simulated credential rotation.
- Account lifecycle audit history.

### 5. Incident Management

- Automated incident detection.
- Severity and priority classification.
- Incident assignment.
- Investigation and resolution workflows.
- Recovery validation.
- Mean Time to Detect (MTTD).
- Mean Time to Resolve (MTTR).
- Incident event history.

### 6. Telemetry Explorer

- Searchable execution logs.
- Execution outcome filtering.
- Historical telemetry analysis.
- Operational error diagnostics.
- Individual execution investigation.
- Related service incident context.
- Monitoring worker log viewer.
- CSV exports.

### 7. Model Registry

- AI model inventory.
- Model ownership.
- Version management.
- Model configuration change history.
- Operational readiness reassessment following
  model version changes.

### 8. Operational Readiness

- Service onboarding assessments.
- Operational readiness checklists.
- Assessment evidence recording.
- Draft and accepted assessment states.
- Portfolio readiness monitoring.

### 9. Audit & Governance

- Centralised operational audit records.
- Model change history.
- Incident lifecycle history.
- Account lifecycle history.
- Operational readiness history.
- Governance risk indicators.
- Audit activity analytics.

---

## Simulated Service Portfolio

| Service | Technology Category |
|---|---|
| Microsoft 365 Copilot | AI Service |
| Billing Automation | Robotic Process Automation |
| Customer Knowledge Agent | AI Agent |
| Power Automate | Low-Code Automation |
| Document Processing Agent | AI Agent |
| Data Refresh Pipeline | Data Service |

These services are simulated representations and do not
connect to the actual products or enterprise platforms.

---

## System Architecture

```mermaid
flowchart TD

    A[Synthetic Service Simulator]
    B[Independent Monitoring Worker]
    C[Telemetry Processing Engine]
    D[Incident Detection Engine]
    E[(SQLite Database)]
    F[SQL Query and Analytics Layer]
    G[Streamlit Control Centre]
    H[Automation Operator]

    B --> A
    A --> C
    C --> D
    C --> E
    D --> E
    E --> F
    F --> G
    G --> H
    H --> G
    G --> E
```

### Architectural Design

The application separates the monitoring worker from the
presentation layer.

The monitoring worker independently generates synthetic
service telemetry and processes operational events.

The Streamlit application retrieves operational information
from SQLite and presents it through nine dashboard modules.

This separation allows monitoring to continue even when
the dashboard is closed, provided the worker remains running.

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Application logic and operational processing |
| Streamlit | Interactive application interface |
| SQLite | Relational database and persistence |
| SQL | Operational queries and data aggregation |
| Pandas | Data transformation and analytics |
| Plotly | Interactive visualisations |
| HTML and CSS | Custom interface and design system |
| PowerShell | Local application startup |
| Git | Source control |

---

## Database Architecture

```mermaid
erDiagram

    SERVICES ||--o{ SERVICE_HEALTH : records
    SERVICES ||--o{ EXECUTION_LOGS : generates
    SERVICES ||--o{ INCIDENTS : experiences
    SERVICES ||--o| AGENT_PROFILES : configures
    SERVICES ||--o| SERVICE_ACCOUNTS : uses
    SERVICES ||--o{ SERVICE_DEPENDENCIES : depends_on
    SERVICES ||--o{ SERVICE_DEPENDENCIES : upstream_for
    SERVICES ||--o| INCIDENT_MONITOR_STATE : tracks
    SERVICES ||--o| SIMPLE_READINESS : assesses
    SERVICES ||--o{ SIMPLE_GOVERNANCE_EVENTS : audits
    INCIDENTS ||--o| INCIDENT_DETAILS : contains
    INCIDENTS ||--o{ INCIDENT_EVENTS : records
    SERVICE_ACCOUNTS ||--o{ ACCOUNT_EVENTS : generates
```

The relational database supports service registration,
historical telemetry, execution logs, incident management,
AI model configuration and operational governance.

Database transactions are used to maintain consistency
when processing telemetry and operational changes.

---

## Project Structure

```text
SENTINEL/
│
├── .streamlit/
│   └── config.toml
│
├── assets/
│   ├── style.css
│   └── final_style.css
│
├── components/
│   └── ui.py
│
├── database/
│   ├── connection.py
│   ├── schema.py
│   ├── seed.py
│   ├── repository.py
│   ├── queries.py
│   ├── live_queries.py
│   ├── performance_queries.py
│   ├── percentile_queries.py
│   ├── reliability_queries.py
│   ├── portfolio_queries.py
│   ├── identity_queries.py
│   ├── incident_queries.py
│   └── governance_queries.py
│
├── modules/
│   ├── overview.py
│   ├── portfolio_health.py
│   ├── agent_health.py
│   ├── account_health.py
│   ├── incident_management.py
│   ├── telemetry_explorer.py
│   └── governance_workspace.py
│
├── services/
│   ├── simulator.py
│   ├── telemetry.py
│   ├── scheduler.py
│   └── historical.py
│
├── tests/
├── app.py
├── start_sentinel.ps1
├── requirements.txt
├── .gitignore
└── README.md
```

Runtime databases, virtual environments and application logs
are excluded from source control.

---

## Installation

### Prerequisites

- Python
- Git
- Windows PowerShell for the optional startup script

### Create a Virtual Environment

```powershell
python -m venv .venv
```

### Install Dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Initialise the Database

Run the following commands in order.

```powershell
.\.venv\Scripts\python.exe -m database.schema

.\.venv\Scripts\python.exe -m database.seed

.\.venv\Scripts\python.exe -m database.portfolio_queries

.\.venv\Scripts\python.exe -m database.identity_queries

.\.venv\Scripts\python.exe -m database.incident_queries

.\.venv\Scripts\python.exe -m database.governance_queries
```

### Generate Historical Telemetry

```powershell
.\.venv\Scripts\python.exe -m services.historical
```

### Start the Application

Terminal 1:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

Terminal 2:

```powershell
.\.venv\Scripts\python.exe -m services.scheduler
```

Open:

http://127.0.0.1:8501

Alternatively, where PowerShell script execution is permitted:

```powershell
.\start_sentinel.ps1
```

Only one monitoring worker should be running at a time.

Fresh-install instructions are subject to final integration
verification.

---

## Operational Monitoring Workflow

1. The monitoring worker initiates a monitoring cycle.
2. The simulator generates synthetic service telemetry.
3. The telemetry engine records service health and executions.
4. Operational rules evaluate service abnormalities.
5. Qualifying failures generate or update incidents.
6. The dashboard retrieves the latest operational information.
7. Operators investigate failures and review recovery evidence.
8. Operational actions generate audit records.

---

## Reliability Engineering Concepts

SENTINEL incorporates several operational reliability concepts:

- Service Level Indicators (SLIs)
- Service Level Objectives (SLOs)
- Error budgets
- Error budget burn rates
- Latency percentiles
- Monitoring heartbeats
- Telemetry freshness
- Incident severity and prioritisation
- Mean Time to Detect
- Mean Time to Resolve
- Service dependency analysis

These concepts are implemented using illustrative operational
thresholds rather than contractual enterprise service targets.

---

## Screenshots

Dashboard screenshots will be added following final
application verification.

---

## Current Limitations

SENTINEL is a development proof of concept.

- Service telemetry is simulated.
- AI token consumption and operating costs are estimated.
- Service account actions do not modify actual credentials.
- Model version changes update local metadata only.
- Operator identities are not authenticated.
- Audit records are not tamper-proof.
- Operational readiness is based on operator attestations.
- Service incident context is not distributed tracing.
- Historical AI model metadata is not versioned per execution.
- SQLite is used for local persistence rather than
  enterprise-scale concurrent workloads.

The application should not be used as a production monitoring,
security or compliance platform.

---

## Potential Future Enhancements

- Integration with Microsoft Azure Monitor.
- Application Insights integration.
- Microsoft Graph API integration.
- Microsoft Entra ID authentication and access monitoring.
- UiPath Orchestrator integration.
- Power Platform administration API integration.
- Real AI agent telemetry.
- Role-based access control.
- Automated alert notifications.
- Containerisation and cloud deployment.
- CI/CD pipelines and automated testing.
- Production-grade database infrastructure.

These are potential extensions and are not currently implemented.

---

## Project Objectives

The project was developed to explore the practical application
of AI and automation operations, operational observability,
service reliability, incident management and governance.

It demonstrates the combination of data analytics,
software development and operational service management
within a unified application.

---

## Disclaimer

SENTINEL is an independent educational portfolio project.

It is not affiliated with Microsoft Sentinel, Microsoft,
UiPath, EDF or any other organisation mentioned in the
simulated service portfolio.

No confidential enterprise information, production credentials
or real customer data is used.
