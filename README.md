# Data Clean Room

> A secure platform for controlled data sharing: upload a dataset, find and neutralise personal data, check its quality, publish it under a legal basis and hand it to consumers only after the owner approves.

[![Backend](https://img.shields.io/badge/backend-FastAPI-009688?logo=fastapi&logoColor=white)](backend)
[![Frontend](https://img.shields.io/badge/frontend-React%20%2B%20Vite-646CFF?logo=react&logoColor=white)](frontend)
[![Database](https://img.shields.io/badge/database-PostgreSQL%2015-4169E1?logo=postgresql&logoColor=white)](docker-compose.yml)

Data Clean Room is a full-stack web application (FastAPI + React + PostgreSQL) that runs locally with a single Docker Compose command.

## Contents

- [Features](#features)
- [Roles](#roles)
- [Architecture](#architecture)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Local development](#local-development)
- [Testing](#testing)
- [API overview](#api-overview)
- [Sample data](#sample-data)
- [Repository structure](#repository-structure)
- [Documentation](#documentation)
- [Team](#team)

## Features

- **Dataset upload** — CSV and JSON up to 50 MB. Encoding (UTF-8, CP1251, Latin-1) and the `,` / `;` separator are detected automatically.
- **Profiling** — column types, null and unique counts, min / max / mean for every column.
- **PII detection** — automatic scan for personal data (names, emails, phones, tax IDs, passports, IBANs, card numbers, addresses); the owner can confirm or dismiss each finding.
- **Anonymisation** — per-column masking, generalisation (dates, ages, addresses) or keyed pseudonymisation with HMAC-SHA256, with a preview before a clean version is created.
- **Quality checks** — YAML rules, a list of violations with row details, duplicate search and a Quality Score.
- **Legal basis registry** — a purpose, validity period and revocation for every dataset.
- **Publication gate** — a dataset is published only if it has a clean version, every PII column is processed, HMAC is backed by a legal basis, a retention date is set and quality is not blocking.
- **Catalogue and data exchange** — consumers browse published datasets, request access; the owner approves or rejects; the requester downloads the anonymised file.
- **Retention** — a background scheduler expires datasets after their retention date: files are deleted, metadata is kept.
- **Audit log** — every significant action is recorded and visible to the Data Steward.
- **Role-based access control** — JWT authentication; foreign resources return `404` so IDs cannot be enumerated.

## Roles

| Role | What they do |
| --- | --- |
| **Data Provider** | Uploads datasets, reviews PII, anonymises, sets quality rules and legal basis, publishes, approves or rejects access requests to own datasets |
| **Data Consumer** | Browses the catalogue of published datasets, requests access, downloads approved data |
| **Data Steward** | Oversees governance: reads datasets and quality reports, manages legal bases, expires datasets manually, views the audit log |
| **Scheduler** (system) | Expires datasets whose retention period has ended |

The full access matrix is in [docs/testing/rbac-matrix.md](docs/testing/rbac-matrix.md).

## Architecture

### Components

```mermaid
flowchart LR
    U([Browser]) -->|HTTP :80| N[nginx<br/>React SPA]
    N -->|/api/* proxy| B[FastAPI backend :8000]
    B --> DB[(PostgreSQL 15)]
    B --> FS[(Dataset files)]
    S[APScheduler<br/>retention job] -.runs inside.-> B
```

![Component diagram](docs/architecture/component.png)

### Deployment

![Deployment diagram](docs/architecture/deployment.png)

### Use cases

![Use case diagram](docs/requirements/use_case_diagram.png)

### Domain model

![Class diagram](docs/architecture/class-diagram.png)

### Dataset lifecycle

```mermaid
stateDiagram-v2
    [*] --> uploaded: Provider uploads CSV/JSON
    uploaded --> uploaded: PII review, anonymisation,<br/>quality rules, legal basis
    uploaded --> published: publication gate passed
    published --> expired: retention date reached<br/>(scheduler or manual)
    expired --> [*]
```

An access request moves through `pending → approved | rejected`, then `approved → downloaded`; it becomes `expired` when its dataset expires.

### Key flows

| Flow | Sequence | Activity |
| --- | --- | --- |
| Publishing a dataset | [sequence-publish.png](docs/architecture/sequence-publish.png) | [activity-publish.png](docs/architecture/activity-publish.png) |
| Data exchange | [sequence-exchange.png](docs/architecture/sequence-exchange.png) | [activity-exchange.png](docs/architecture/activity-exchange.png) |
| Retention (UC-13) | [sequence-uc13-expire.png](docs/architecture/sequence-uc13-expire.png) | — |

PlantUML (`.puml`) and draw.io (`.drawio`) files next to each PNG are the source of truth.

## Quick start

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker Engine with the Compose plugin)
- Git
- Python 3 (only to generate the HMAC key)

### Run the full stack

```bash
git clone https://github.com/olesJS/data_clean_room.git
cd data_clean_room

# 1. Create .env and add a strong HMAC key
cp .env.example .env
python3 -c "import secrets; print('HMAC_KEY=' + secrets.token_hex(32))" >> .env

# 2. Build and start db, backend and frontend
docker compose up --build -d

# 3. Check that everything is up
docker compose ps
curl http://localhost:8000/health
```

Database migrations run automatically before the backend starts, and demo users are created on first launch.

| Service | URL |
| --- | --- |
| Web app | <http://localhost> |
| REST API | <http://localhost:8000> |
| Swagger UI | <http://localhost:8000/docs> |
| PostgreSQL | `localhost:5432` |

### Demo accounts

| Email | Password | Role |
| --- | --- | --- |
| `provider@example.com` | `password123` | Data Provider |
| `consumer@example.com` | `password123` | Data Consumer |
| `steward@example.com` | `password123` | Data Steward |

> [!WARNING]
> These accounts and the default `SECRET_KEY` are for local use only.

### Stop and reset

```bash
docker compose down        # stop containers, keep data
docker compose down -v     # stop and delete the database volume (clean start)
```

After pulling changes that add migrations to a database you already initialised, do a clean start:

```bash
docker compose down -v && docker compose up --build -d
```

### Troubleshooting

- **`HMAC_KEY` error on start** — the key is missing from `.env`; run step 1 again.
- **Port 5432 is already in use** — a local PostgreSQL is running. Stop it, or change the published port in `docker-compose.yml` (for example `"5433:5432"`). The backend talks to the database inside the Docker network, so the app keeps working.
- **Port 80 is already in use** — change `"80:80"` to e.g. `"8080:80"` and open <http://localhost:8080>.
- **Logs** — `docker compose logs -f backend` (or `frontend`, `db`).

## Configuration

Variables in `.env` (see [.env.example](.env.example)):

| Variable | Default | Purpose |
| --- | --- | --- |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `postgres` / `postgres_password` / `app_db` | Database credentials |
| `SECRET_KEY` | `dev_secret_key_change_in_production` | JWT signing key |
| `HMAC_KEY` | — (**required**) | Key for HMAC-SHA256 pseudonymisation |
| `RETENTION_SCHEDULER_ENABLED` | `true` | `false` disables the retention job |
| `RETENTION_CHECK_INTERVAL_SECONDS` | `3600` | Interval between retention passes |

The backend rejects uploads over 50 MB with a `400` message. nginx in the frontend container accepts bodies up to 55 MB, so that message reaches the user instead of a generic nginx `413`.

Frontend variables (see [frontend/.env.example](frontend/.env.example)):

| Variable | Purpose |
| --- | --- |
| `VITE_API_URL` | API base URL; empty means same origin (`/api` proxy) |
| `VITE_PROXY_TARGET` | Backend for the Vite dev-server proxy (default `http://localhost:8000`) |
| `VITE_USE_MOCK` | `true` runs the UI on mock data without a backend |

## Local development

### Backend (FastAPI)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Start only the database in Docker
docker compose up -d db

export DATABASE_URL=postgresql://postgres:postgres_password@localhost:5432/app_db
export HMAC_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")

alembic upgrade head              # apply migrations
uvicorn app.main:app --reload     # http://localhost:8000
```

Migrations:

```bash
alembic upgrade head                                   # apply all
alembic revision --autogenerate -m "describe change"   # create after model changes
```

Run one retention pass immediately (for demos and manual tests):

```bash
docker compose exec backend python -m app.services.retention
# or locally: cd backend && python -m app.services.retention
```

### Frontend (React + Vite)

```bash
cd frontend
cp .env.example .env    # set VITE_USE_MOCK=false to use the real backend
npm ci
npm run dev             # http://localhost:5173, /api is proxied to the backend
```

```bash
npm run lint
npm run typecheck
npm run build
```

## Testing

The backend has 200+ pytest tests: unit tests (profiler, PII, anonymiser, quality engine, publication gate, retention), API tests, the RBAC matrix and an end-to-end scenario.

```bash
# Locally, against an in-memory SQLite database
cd backend
ENV=test DATABASE_URL=sqlite:///:memory: pytest
ruff check .

# Or inside the running container
docker compose exec backend pytest
```

Manual test cases per use case are in [docs/testing](docs/testing).

### Continuous integration

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push and pull request to `main` and `develop`:

1. Backend — Ruff and pytest
2. Frontend — ESLint and production build
3. Docker Compose — build the stack and smoke-test the backend and frontend health endpoints

## API overview

Interactive documentation with request schemas is at <http://localhost:8000/docs>. All endpoints except health checks and login need a `Bearer` token from `POST /api/auth/login`.

| Area | Endpoints |
| --- | --- |
| Auth | `POST /api/auth/login`, `GET /api/auth/me` |
| Datasets | `POST /api/datasets`, `GET /api/datasets`, `GET /api/datasets/{id}/profile`, `PATCH /api/datasets/{id}/metadata` |
| PII | `GET /api/datasets/{id}/pii`, `PATCH /api/datasets/{id}/pii/{column}` |
| Anonymisation | `POST /api/datasets/{id}/anonymize/preview`, `POST /api/datasets/{id}/anonymize` |
| Quality | `GET /api/datasets/{id}/quality-rules`, `GET /api/datasets/{id}/quality-violations` |
| Legal basis | `POST /api/datasets/{id}/legal-basis`, `GET /api/datasets/{id}/legal-basis`, `POST /api/legal-basis/{id}/revoke` |
| Publication | `GET /api/datasets/{id}/publish/check`, `POST /api/datasets/{id}/publish` |
| Catalogue | `GET /api/catalog`, `GET /api/catalog/{id}` |
| Exchange | `POST /api/requests`, `GET /api/requests`, `POST /api/requests/{id}/approve`, `POST /api/requests/{id}/reject`, `GET /api/requests/{id}/download` |
| Retention | `POST /api/datasets/{id}/expire` |
| Audit | `GET /api/audit` |
| Health | `GET /health`, `GET /health/db` |

Quick check with curl:

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"provider@example.com","password":"password123"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

curl -H "Authorization: Bearer $TOKEN" \
  -F "file=@data/payroll.csv" http://localhost:8000/api/datasets
```

## Sample data

The [`data/`](data) folder holds files for demos and tests:

| Path | Contents |
| --- | --- |
| `payroll.csv` + `payroll_rules.yaml` | Payroll dataset with PII and its quality rules |
| `customers.json` + `customers_rules.yaml` | Customer dataset in JSON and its quality rules |
| `alt/` | The same data in CP1251 with `;` separators |
| `invalid/` | Empty, header-only, malformed and unsupported files for negative tests |
| `pii/` | PII detection benchmark with ground truth and traps |
| `defects.md`, `defects_manifest.csv` | Deliberate quality defects in the samples |

## Repository structure

```text
.
├── backend/
│   ├── app/
│   │   ├── routers/        # API endpoints per area
│   │   ├── services/       # PII, anonymiser, quality engine, publication gate, retention
│   │   ├── models.py       # SQLAlchemy models
│   │   ├── auth.py         # JWT and role checks
│   │   └── scheduler.py    # APScheduler retention job
│   ├── alembic/            # Database migrations
│   └── tests/              # pytest suite
├── frontend/
│   ├── src/pages/          # One page per use case
│   ├── src/api/            # API client and mocks
│   └── nginx.conf          # SPA hosting and /api proxy
├── data/                   # Sample datasets and quality rules
├── docs/                   # Requirements, architecture, governance, testing
├── .github/workflows/      # CI
├── docker-compose.yml
└── .env.example
```

## Documentation

- **Requirements** — [use case diagram](docs/requirements/use_case_diagram.png), use case specifications, non-functional requirements, SWOT and PRESTCOM analyses (`docs/requirements/*.docx`)
- **Architecture** — [diagrams and overview](docs/architecture/README.md), [Zachman matrix](docs/architecture/zachman-matrix.md), [diagram–code consistency](docs/architecture/diagram-consistency.md)
- **Decisions** — [ADR-001: stack, modules, Git workflow](docs/adr/ADR-001-stack-modules-git.md), [ADR-002: UC-06–UC-10 discrepancies and retention](docs/adr/ADR-002-discrepancies-uc06-uc10.md)
- **Data governance** — [requirements](docs/governance/data-governance-requirements.md), [data dictionary](docs/governance/data-dictionary.md)
- **Testing** — [RBAC matrix](docs/testing/rbac-matrix.md), [manual test cases](docs/testing)

## Team

| Member | GitHub | Role | Main contributions |
| --- | --- | --- | --- |
| **Oleksii Yakymchuk** | [olesJS](https://github.com/olesJS) | Project lead, QA | Test cases per use case, RBAC and publication-gate autotests, synthetic datasets with planted defects, regression testing |
| **Anhelina Shybivska** | [shybivska](https://github.com/shybivska) | Business analyst | Use case diagram and specifications, activity diagrams, non-functional requirements, PRESTCOM and SWOT analyses |
| **Dmytro Petruniv** | [dmyrkoo](https://github.com/dmyrkoo) | Architect, Data Governance | ADRs, class and sequence diagrams, Zachman matrix, data governance requirements, legal basis, publication gate, retention and audit design |
| **Nazar Shtym** | [samura1h](https://github.com/samura1h) | Backend developer | Repository and CI, database schema, REST API, upload and profiling, quality engine, PII detector, anonymisation, data exchange, catalogue |
| **Sofiia Shpitser** | [sonuax](https://github.com/sonuax) | Frontend developer | Figma mock-ups, React UI: profiling, PII review, before/after anonymisation, publication, catalogue, access requests, Data Steward panel |
